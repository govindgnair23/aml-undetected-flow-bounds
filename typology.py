"""One optimiser for any typology: reads a file of assumptions and rules (typologies/*.toml) and finds
the most a customer can move through their accounts in one episode with no alert.

  python3 typology.py typologies/mule.toml                          write the full report
  python3 typology.py typologies/mule.toml --ask                    one answer per segment, in seconds
  python3 typology.py typologies/mule.toml --ask --set sender_limit=5000 --set accounts=2
  python3 typology.py typologies/mule.toml --ask --without M01,M02 --scope customer

An episode is a few days long, so the model works on real days. Accounts are separate columns; rules with
scope "account" bind each column, rules with scope "customer" bind their sum. Senders are counted, not
tracked one by one: m senders can carry a total T, each under the limit V and under a share p of it, iff
T <= m*V and m >= 1/p (split it equally). The upper bound uses only those facts. The plan then assigns real
senders to real credits, and engine.py replays it transaction by transaction. If no assignment fits the credits
the solver chose, it solves again with a sender pattern that always can be assigned (PATTERNS).
"""
import argparse
import csv
import datetime
import math
import tomllib

import pulp

from engine import Txn, evaluate_scoped, split_cents
from library import (BAND_LOW, CHANNELS, CTR_LIMIT, DAYS, MONTH_OF_DAY, SEGMENTS, YEAR, library)
from model import EXACT_TOL, MIN_TXN, GridMILP

CAP_DAYS = 30
MARGIN = 5.0    # dollars the plan keeps clear of each threshold (covers rounding many credits to cents)
MID = 9         # an episode starting here is inside one month
TIME = 20       # seconds per solve
NO_HISTORY = {c: [0, 0, 0] for c in CHANNELS}  # the episode starts after a quiet week, the worst case
# "free": any credits, assigned afterwards. "same": every batch of credits (one account, one day) has one equal
# credit from each sender. "distinct": every credit has its own sender.
PATTERNS = ("free", "same", "distinct")
SENDER_RULES = ("sender_count", "sender_share")
KNOWN = {"window_days", "accounts", "sender_limit", "own_transfers", "account_status", "funding"}


def load(path):
    spec = tomllib.load(open(path, "rb"))
    if set(spec["assumptions"]) != KNOWN:
        raise SystemExit(f"assumptions must be exactly {sorted(KNOWN)}")
    return spec


def rules_for(spec, seg, status):
    lib, out = {r["id"]: r for r in library(seg)}, []
    for r in spec["rules"]:
        if status not in r.get("applies_to", [status]):
            continue
        full = dict(r, X=r["X"][seg]) if "type" in r else dict(lib[r["id"]], scope=r["scope"])
        if full["type"] in SENDER_RULES and full["window"] < spec["assumptions"]["window_days"]:
            raise SystemExit(f"{r['id']}: a sender rule needs a window at least as long as the episode")
        if full["type"] in ("amount_growth", "amount_zscore") or {full.get(k) for k in ("grp", "num", "den")} & {"HR", "HRIN", "FW"}:
            raise SystemExit(f"{r['id']}: long-run and high-risk-country rules are not supported here")
        out.append(full)
    return out


def limits_for(spec, seg):
    return dict(SEGMENTS[seg]["envelope"], **spec.get("limits", {}).get(seg, {}))


class EpisodeMILP(GridMILP):
    def __init__(self, rules, lim, a, start, mode, leaves, pattern="free"):
        self.pattern = pattern
        self.hist, self.mode, self.mg, self.k = NO_HISTORY, mode, MARGIN if mode == "lower" else 0.0, 0
        self.A, self.X, V = a["accounts"], a["window_days"], a["sender_limit"]
        self.grid = [(d, 1) for _ in range(self.A) for d in range(start, start + self.X)]
        self.month_of = [MONTH_OF_DAY[d] for d, _ in self.grid]
        self.prob = P = pulp.LpProblem("episode", pulp.LpMaximize)
        lower, I, cap, ncap = mode == "lower", range(len(self.grid)), lim["in_cap"], lim["count_cap"]
        self.acct = [[i for i in I if i // self.X == q] for q in range(self.A)]
        ctr = CTR_LIMIT - (0.01 if lower else 0)
        cash = min(ctr, lim["cash_cap"]) if "cash" in a["funding"] else 0
        ub = {"DOM": cap, "ELEC": cap if "electronic" in a["funding"] else 0, "CASHB": cash, "CASHL": cash}
        ub = {c: ub.get(c, 0) for c in CHANNELS}
        self.amt = {c: [pulp.LpVariable(f"a_{c}_{i}", 0, ub[c]) for i in I] for c in CHANNELS}
        self.cnt = {c: [pulp.LpVariable(f"n_{c}_{i}", 0, ncap if ub[c] else 0, cat="Integer") for i in I] for c in CHANNELS}
        for i in I:
            for c in ("DOM", "ELEC", "CASHB", "CASHL"):
                most = min(ub[c], V) if c == "ELEC" and V else ub[c]
                P += self.amt[c][i] <= most * self.cnt[c][i]
                P += self.amt[c][i] >= (MIN_TXN if lower else 0) * self.cnt[c][i]
            P += self.amt["CASHB"][i] >= BAND_LOW * self.cnt["CASHB"][i]
            P += self.amt["CASHL"][i] <= (BAND_LOW - (0.01 if lower else 0)) * self.cnt["CASHL"][i]
        # customer limits, over all accounts (an episode is shorter than 30 days)
        P += self.S("IN", I) <= cap
        P += self.S("CASH", I) <= lim["cash_cap"]
        P += self.N("IN", I) + self.N("OUT", I) <= ncap
        for t in range(self.X):
            P += self.S("CASH", self.day(t)) <= ctr
        # money leaves after it arrives: from the same account, or from any if own transfers are allowed
        for pool in ([list(I)] if a["own_transfers"] else self.acct):
            for t in range(self.X):
                past = [i for i in pool if i % self.X <= t]
                P += self.S("OUT", past) <= self.S("IN", past)
            if leaves == "all":
                P += self.S("OUT", pool) == self.S("IN", pool)
        # senders: m[q] different ones pay account q, M in all
        self.m = [pulp.LpVariable(f"m_{q}", 0, ncap, cat="Integer") for q in range(self.A)]
        self.M = pulp.LpVariable("M", 0, ncap, cat="Integer")
        P += self.M <= pulp.lpSum(self.m)
        most = min(V, cap) if V else cap
        P += self.S("ELEC", I) <= most * self.M
        for q, ps in enumerate(self.acct):
            P += self.m[q] <= self.M
            P += self.m[q] <= self.N("ELEC", ps)
            P += self.S("ELEC", ps) <= most * self.m[q]
            if lower:  # one credit per sender, account and day
                for i in ps:
                    P += self.cnt["ELEC"][i] <= self.m[q]
        need = max([math.ceil(1 / r["p"] - 1e-9) for r in rules if r["type"] == "sender_share"], default=1)
        for i in I if pattern != "free" else ():
            on, n = pulp.LpVariable(f"batch_{i}", cat="Binary"), self.cnt["ELEC"][i]
            P += n <= ncap * on
            if pattern == "same":
                P += n <= self.M
                P += n >= self.M - ncap * (1 - on)
            else:
                P += n >= need * on
        if pattern == "distinct":
            P += self.M == self.N("ELEC", I)
            for q, ps in enumerate(self.acct):
                P += self.m[q] == self.N("ELEC", ps)
        if not any(r["scope"] == "account" and r["type"] == "single_txn" for r in rules):  # accounts are alike
            for q in range(self.A - 1):
                P += self.S("IN", self.acct[q]) >= self.S("IN", self.acct[q + 1])
        self.active = None
        for r in rules:
            self._encode(r)
        self.B = self.S("OUT", I)
        P += (self.B - 1e-6 * self.S("IN", I) - 1e-3 * (self.N("IN", I) + self.N("OUT", I))) if lower else self.B

    def day(self, t):
        return [i for i in range(len(self.grid)) if i % self.X == t]

    def _windows(self, r):
        """Every real window (nothing happens outside the episode), split by account unless customer-wide."""
        mode, self.mode = self.mode, "lower"
        base = super()._windows(r)
        self.mode = mode
        if r["scope"] == "customer":
            return base
        return [([i for i in ps if i // self.X == q], h) for ps, h in base if ps for q in range(self.A)]

    def _encode(self, r):
        if r["type"] not in SENDER_RULES:
            return super()._encode(r)
        groups = [(list(range(len(self.grid))), self.M)] if r["scope"] == "customer" else list(zip(self.acct, self.m))
        for ps, m in groups:
            quiet = [(self.S("ELEC", ps), r["X"] - self.mg)]
            if r["type"] == "sender_count":
                self._any([quiet, [(m + 0, r["k"] - 1)]])
                continue
            need = math.ceil(1 / r["p"] - 1e-9)  # fewest senders that keep every share at or below p
            ok = [(need - m, 0)]
            if self.mode == "lower":  # enough senders on every day used, so every window is quiet
                for t in range(self.X):
                    on = pulp.LpVariable(f"on_{r['id']}_{ps[0]}_{t}", cat="Binary")
                    pt = [i for i in ps if i % self.X == t]
                    self.prob += self.N("ELEC", pt) <= sum(self.cnt["ELEC"][i].upBound for i in pt) * on
                    ok.append((need * on - self.N("ELEC", pt), 0))
            self._any([quiet, ok])


def build_plan(mip, rows, a, rules):
    """Assign senders to credits: account q draws on its own m[q] of the M senders. Returns transactions."""
    M, X = round(mip.M.value()), mip.X
    pools, at = [], 0
    for q in range(mip.A):
        n = round(mip.m[q].value())
        pools.append([(at + j) % M + 1 for j in range(n)] if n else [])
        at += n
    slots = []  # (grid index, sender)
    for q, ps in enumerate(mip.acct):
        ptr = 0
        for i in ps:
            for _ in range(rows[i]["nELEC"]):
                if mip.pattern == "free":
                    slots.append((i, pools[q][ptr % len(pools[q])]))
                elif mip.pattern == "same":
                    slots.append((i, 1 + sum(g == i for g, _ in slots)))
                else:
                    slots.append((i, 1 + len(slots)))
                ptr += 1
    P = pulp.LpProblem("senders", pulp.LpMinimize)
    x = [pulp.LpVariable(f"x{j}", MIN_TXN) for j in range(len(slots))]
    top = pulp.LpVariable("top", 0)
    P += top
    for i, row in enumerate(rows):
        if row["nELEC"]:
            P += pulp.lpSum(v for v, (g, _) in zip(x, slots) if g == i) == row["ELEC"]
    for s in {s for _, s in slots}:
        mine = pulp.lpSum(v for v, (_, k) in zip(x, slots) if k == s)
        P += mine <= top
        if a["sender_limit"]:
            P += mine <= a["sender_limit"]
    for r in rules:
        if r["type"] != "sender_share":
            continue
        for ps in ([range(len(rows))] if r["scope"] == "customer" else mip.acct):
            if sum(rows[i]["ELEC"] for i in ps) <= r["X"] - 1:
                continue
            for t in range(X):
                pt = {i for i in ps if i % X == t}
                tot = sum(rows[i]["ELEC"] for i in pt)
                for s in {s for g, s in slots if g in pt}:
                    P += pulp.lpSum(v for v, (g, k) in zip(x, slots) if g in pt and k == s) <= r["p"] * tot + 1e-6
    if slots and pulp.LpStatus[P.solve(pulp.HiGHS(msg=False, timeLimit=TIME, threads=1))] != "Optimal":
        return None
    tx = [Txn(mip.grid[g][0], "ELEC", math.floor(v.value() * 100 + 0.01), g // X + 1, s) for v, (g, s) in zip(x, slots)]
    lost = sum(round(r["ELEC"] * 100) for r in rows) - sum(t.amount_cents for t in tx)  # cents lost to rounding
    for i, row in enumerate(rows):
        for c, ch in (("CASHB", "CASH"), ("CASHL", "CASH"), ("DOM", "DOM")):
            if row["n" + c] and row[c] > 0.005:
                tx += [Txn(mip.grid[i][0], ch, z, i // X + 1) for z in split_cents(round(row[c] * 100), row["n" + c])]
    for t in sorted((t for t in tx if t.channel == "DOM"), key=lambda t: (-t.day, -t.amount_cents)):
        cut = min(max(lost, 0), t.amount_cents - MIN_TXN * 100)  # send out only what came in
        t.amount_cents -= cut
        lost -= cut
    return tx


def verify(tx, rules, lim, a, leaves):
    """Independent of the model: alerts, customer limits, sender limit, and money leaving after it arrives."""
    alerts, issues = evaluate_scoped(rules, tx, NO_HISTORY)
    c_in = [t for t in tx if t.channel != "DOM"]
    by = {}
    for t in c_in:
        if t.channel == "ELEC":
            by[t.sender] = by.get(t.sender, 0) + t.amount_cents
    ok = (sum(t.amount_cents for t in c_in) <= lim["in_cap"] * 100
          and sum(t.amount_cents for t in c_in if t.channel == "CASH") <= lim["cash_cap"] * 100
          and len(tx) <= lim["count_cap"] and 0 not in by
          and (not a["sender_limit"] or max(by.values(), default=0) <= a["sender_limit"] * 100)
          and max(t.day for t in tx) - min(t.day for t in tx) < a["window_days"]
          and max(t.account for t in tx) <= a["accounts"])
    for q in ([None] if a["own_transfers"] else range(1, a["accounts"] + 1)):
        mine, bal = [t for t in tx if q in (None, t.account)], 0
        for t in sorted(mine, key=lambda t: (t.day, t.channel == "DOM")):
            bal += -t.amount_cents if t.channel == "DOM" else t.amount_cents
            ok = ok and bal >= -1
        ok = ok and (leaves == "part" or abs(bal) <= 1)
    return ok and not alerts and not issues


def solve(rules, lim, a, leaves):
    """Bracket the most that moves through the customer: dict(lower, upper, plan)."""
    starts = [MID] + ([31 - j for j in range(1, a["window_days"])] if any(r["window"] == "month" for r in rules) else [])
    ups = []
    for s in starts:  # inside a month, or straddling a month end in each possible way
        u = EpisodeMILP(rules, lim, a, s, "upper", leaves).solve(TIME, 1)
        ups.append((u["bound"] if u else lim["in_cap"], s))
    ups.sort(key=lambda z: -z[0])
    res = dict(upper=ups[0][0], lower=0.0, plan=None)
    for bound, s in ups:
        if bound <= res["lower"] + EXACT_TOL:
            break
        for pattern in PATTERNS:
            mip = EpisodeMILP(rules, lim, a, s, "lower", leaves, pattern)
            lo = mip.solve(TIME, 1)
            tx = build_plan(mip, lo["rows"], a, rules) if lo and lo["best"] > 1 else None
            if tx and verify(tx, rules, lim, a, leaves):
                b = sum(t.amount_cents for t in tx if t.channel == "DOM") / 100
                if b > res["lower"]:
                    res.update(lower=b, plan=tx)
            if bound <= res["lower"] + EXACT_TOL:
                break
    return res


def case(job):
    """job: key, spec, segment, changes to assumptions, rule ids (None = all), scope override, leaves."""
    key, spec, seg, change, ids, scope, leaves = job
    a = dict(spec["assumptions"], **change)
    rules = [dict(r, scope=scope or r["scope"]) for r in rules_for(spec, seg, a["account_status"]) if ids is None or r["id"] in ids]
    return key, solve(rules, limits_for(spec, seg), a, leaves)


def money(x):
    return f"${x:,.0f}"


def rng(r):
    """The upper bound when a verified plan comes within $100 of it, else the range."""
    return money(r["upper"]) if r["upper"] - r["lower"] <= EXACT_TOL else f"{money(r['lower'])} – {money(r['upper'])}"


def write_plan(path, tx):
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "account", "channel", "sender", "amount"])
        for t in sorted(tx, key=lambda t: (t.day, t.channel == "DOM", t.account)):
            w.writerow([(datetime.date(YEAR, 1, 1) + datetime.timedelta(days=t.day)).strftime("%d %b"), t.account,
                        "OUT" if t.channel == "DOM" else t.channel, t.sender or "", f"{t.amount_cents / 100:.2f}"])


def parse_set(items, known):
    out = {}
    for it in items:
        k, v = it.split("=", 1)
        if k not in known:
            raise SystemExit(f"unknown assumption {k}; choose from {', '.join(known)}")
        old = known[k]
        out[k] = (v.lower() in ("true", "yes", "1") if isinstance(old, bool) else int(v) if isinstance(old, int)
                  else v.split(",") if isinstance(old, list) else v)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("typology")
    ap.add_argument("--ask", action="store_true", help="print one answer per segment instead of the report")
    ap.add_argument("--set", action="append", default=[], metavar="ASSUMPTION=VALUE")
    ap.add_argument("--without", default="", help="rule ids to switch off")
    ap.add_argument("--scope", choices=("account", "customer"), help="put every rule on this scope")
    a = ap.parse_args()
    spec = load(a.typology)
    spec["assumptions"].update(parse_set(a.set, spec["assumptions"]))
    A = spec["assumptions"]
    if not (1 <= A["window_days"] <= 21 and A["accounts"] >= 1 and A["account_status"] in ("established", "new", "dormant")
            and set(A["funding"]) <= {"electronic", "cash"} and A["funding"]):
        raise SystemExit(f"check the assumptions: {A}")
    spec["rules"] = [r for r in spec["rules"] if r["id"] not in a.without.split(",")]
    if not a.ask:
        import typology_report
        return typology_report.write(a.typology, spec, a.scope)
    print(", ".join(f"{k} = {v}" for k, v in A.items()))
    for seg in SEGMENTS:
        inh, al, pt = (case((0, spec, seg, {}, ids, a.scope, lv))[1] for ids, lv in (((), "all"), (None, "all"), (None, "part")))
        print(f"{seg}: no rules {rng(inh)}; with rules {rng(al)} if all leaves, {rng(pt)} if some stays")


if __name__ == "__main__":
    main()
