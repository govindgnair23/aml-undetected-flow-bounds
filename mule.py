"""Money mule typology: the most that can pass through one account with no alert.

Episode: money arrives and leaves again inside a window of X days, counting the arrival day (X = 1 is
in and out on the same day). Two horizons:
  episode  one X-day window, with nothing else in the account; the worst start day is found
  90 days  repeated pass-through over 90 days, each dollar leaving within X days of arriving
and two versions of "leaves":
  all      every dollar received leaves inside the window (the mule keeps nothing)
  part     some money may stay behind; only what leaves inside the window is counted

Unlike model.py this works on real days, so an episode is solved exactly: the upper and lower models
differ only in the $1 safety margins. The rules, the encodings (GridMILP) and the engine are shared.

  python3 mule.py                              default window (5 days), report for 1, 3 and 5 days
  python3 mule.py --window 7                   another default window
  python3 mule.py --rules R05,R15,R17          another choice of rules
"""
import argparse
import csv
import datetime
import multiprocessing as mp

import pulp

from engine import evaluate, witness_transactions
from library import (BAND_LOW, CHANNELS, CTR_LIMIT, DAYS, GROUPS, MONTH_OF_DAY, SEGMENTS, YEAR, history,
                     library)
from model import EXACT_TOL, MARGIN, MIN_TXN, GridMILP, to_days

HORIZON = 90      # 1 January to 31 March: three whole calendar months
CAP_DAYS = 30     # customer limits apply to any 30 days, so an episode cannot double them at a month end
LONG_RUN = ("R08", "R21")  # change against the previous 3 months: measured separately, not in the set
RULES = ("R05", "R07", "R09", "R10", "R12", "R13", "R15", "R17")
WINDOWS = (1, 3, 5)
FUNDING = {"any": ("ELEC", "CASHB", "CASHL"), "cash": ("CASHB", "CASHL")}
T_EPISODE, T_HORIZON = 30, 100  # seconds per solve


class MuleMILP(GridMILP):
    def __init__(self, rules, env, hist, days, X, mode, leaves, funding="any"):
        self.grid, self.hist, self.mode = [(d, 1) for d in days], hist, mode
        self.mg = MARGIN if mode == "lower" else 0.0
        self.month_of = [MONTH_OF_DAY[d] for d in days]
        self.k = 0
        self.prob = P = pulp.LpProblem("mule", pulp.LpMaximize)
        lower, I = mode == "lower", range(len(days))
        ctr_day = CTR_LIMIT - (0.01 if lower else 0)
        cap = {"ELEC": env["in_cap"], "DOM": env["in_cap"] * HORIZON // CAP_DAYS,
               "CASHB": min(ctr_day, env["cash_cap"]), "CASHL": min(ctr_day, env["cash_cap"])}
        # Outflow uses one channel: DOM sits in the fewest rules, so any other only adds constraints.
        # High-risk wires are left out because the rules that watch them are not in the mule set.
        use = set(FUNDING[funding]) | {"DOM"}
        ub = {c: cap.get(c, 0) if c in use else 0 for c in CHANNELS}
        self.amt = {c: [pulp.LpVariable(f"a_{c}_{i}", 0, ub[c]) for i in I] for c in CHANNELS}
        self.cnt = {c: [pulp.LpVariable(f"n_{c}_{i}", 0, env["count_cap"] if ub[c] else 0, cat="Integer")
                        for i in I] for c in CHANNELS}
        for i in I:
            for c in use:
                P += self.amt[c][i] <= ub[c] * self.cnt[c][i]
                P += self.amt[c][i] >= (MIN_TXN if lower else 0) * self.cnt[c][i]
            P += self.amt["CASHB"][i] >= BAND_LOW * self.cnt["CASHB"][i]
            P += self.amt["CASHL"][i] <= (BAND_LOW - (0.01 if lower else 0)) * self.cnt["CASHL"][i]
            P += self.S("CASH", [i]) <= ctr_day
        for i in I:  # customer limits over any 30 days
            ps = [j for j in I if 0 <= days[j] - days[i] < CAP_DAYS]
            P += self.S("IN", ps) <= env["in_cap"]
            P += self.S("CASH", ps) <= env["cash_cap"]
            P += self.N("IN", ps) + self.N("OUT", ps) <= env["count_cap"]
        # f[i, j]: dollars that arrive on day i and leave on day j. Any other outflow could only help
        # rules fire, so all outflow is pass-through.
        f = {(i, j): pulp.LpVariable(f"f_{i}_{j}", 0) for i in I for j in I if 0 <= days[j] - days[i] < X}
        for i in I:
            kept_in = pulp.lpSum(v for (a, _), v in f.items() if a == i)
            P += (kept_in == self.S("IN", [i])) if leaves == "all" else (kept_in <= self.S("IN", [i]))
            P += self.S("OUT", [i]) == pulp.lpSum(v for (_, b), v in f.items() if b == i)
        for r in rules:
            self._encode(r)
        self.B = self.S("OUT", I)
        P += (self.B - 1e-6 * self.S("IN", I) - 1e-4 * (self.N("IN", I) + self.N("OUT", I))) if lower else self.B

    def _windows(self, r):
        """Days outside the grid hold no activity, so every real window is exact in both modes."""
        mode, self.mode = self.mode, "lower"
        try:
            return super()._windows(r)
        finally:
            self.mode = mode


def passed_through(days, X):
    """Independent measure of a plan: match each outflow to the oldest money still inside its window."""
    held, total = [], 0
    for d, row in enumerate(days):
        held = [[a, m] for a, m in held if d - a < X and m > 0]
        held.append([d, sum(round(row[c] * 100) for c in GROUPS["IN"])])
        out = sum(round(row[c] * 100) for c in GROUPS["OUT"])
        for h in held:
            m = min(h[1], out)
            h[1] -= m
            out -= m
            total += m
    return total / 100


def verify(days, rules, env, hist, X, leaves):
    """Replay through the engine, and check the customer limits and the holding time from the plan."""
    alerts, _, issues = evaluate(rules, witness_transactions(days), hist, True)
    tin = [round(sum(r[c] for c in GROUPS["IN"]), 2) for r in days]
    cash = [round(sum(r[c] for c in GROUPS["CASH"]), 2) for r in days]
    n = [sum(r["n" + c] for c in CHANNELS) for r in days]
    caps = all(sum(tin[d:d + CAP_DAYS]) <= env["in_cap"] + 0.05 and
               sum(cash[d:d + CAP_DAYS]) <= env["cash_cap"] + 0.05 and
               sum(n[d:d + CAP_DAYS]) <= env["count_cap"] for d in range(DAYS))
    out = sum(r[c] for r in days for c in GROUPS["OUT"])
    moved = passed_through(days, X)
    held_ok = abs(moved - out) < 0.5 and (leaves == "part" or abs(moved - sum(tin)) < 0.5)
    return not alerts and not issues and caps and held_ok


def starts(X, hist):
    """Start days that differ: days since the horizon began (up to the longest rolling window, only if
    there is history) and how the episode splits over calendar months. One start of each kind."""
    seen = {}
    for s in range(HORIZON - X + 1):
        ms = [MONTH_OF_DAY[d] for d in range(s, s + X)]
        near = min(s, 6) if any(any(v) for v in hist.values()) else 0
        seen.setdefault((near, ms.count(ms[0]), ms[-1] - ms[0]), s)
    return list(seen.values())


def solve(rules, env, hist, X, leaves, horizon, funding="any"):
    """Bracket the most that passes through: dict(lower, upper, days, start)."""
    T = T_EPISODE if horizon == "episode" else T_HORIZON
    grids = [list(range(s, s + X)) for s in starts(X, hist)] if horizon == "episode" else [list(range(HORIZON))]
    ups = []
    for g in grids:
        u = MuleMILP(rules, env, hist, g, X, "upper", leaves, funding).solve(T, 1)
        if u is None:  # no plan, or no answer in time
            u = dict(bound=env["in_cap"] * (1 if horizon == "episode" else HORIZON // CAP_DAYS))
        ups.append((u["bound"], g))
    ups.sort(key=lambda x: -x[0])
    res = dict(upper=ups[0][0], lower=0.0, days=None, start=None)
    for bound, g in ups:
        if bound <= res["lower"] + EXACT_TOL:
            break
        lo = MuleMILP(rules, env, hist, g, X, "lower", leaves, funding).solve(T, 1)
        if not lo:
            continue
        days = to_days([(d, 1) for d in g], lo["rows"])
        b = passed_through(days, X)
        if b > res["lower"] and verify(days, rules, env, hist, X, leaves):
            res.update(lower=b, days=days, start=g[0])
    return res


def case(a):
    key, seg, ids, X, leaves, horizon, funding, new, mult = a
    s = SEGMENTS[seg]
    env = dict(s["envelope"], in_cap=s["envelope"]["in_cap"] * mult, cash_cap=s["envelope"]["cash_cap"] * mult)
    hist = {c: [0, 0, 0] for c in history(seg)} if new else history(seg)
    return key, solve([r for r in library(seg) if r["id"] in ids], env, hist, X, leaves, horizon, funding)


# Rules a mule programme would normally have and this library does not. Each needs data the model lacks.
MISSING = [
    ("New account", "High pass-through in the first weeks after opening", "Account opening date",
     "Rapid receipt and forwarding by students: [NCA, Jan 2025](https://www.nationalcrimeagency.gov.uk/who-we-are/publications/738-sars-reporter-booklet-january-2025/file)"),
    ("Dormant account", "Sudden activity after a long quiet period", "Date of last activity",
     "Large withdrawals from a previously dormant account: [HKMA, May 2023](https://www.hkma.gov.hk/media/eng/doc/key-information/guidelines-and-circular/guideline/Guideline_on_AML-CFT_(for_SVFs)_eng_May%202023.pdf)"),
    ("Number of senders", "Many unrelated senders in a few days", "Counterparty identifier",
     "Several P2P payments from unrelated accounts, then rapid transfer out: [FinCEN, Sep 2025](https://www.fincen.gov/system/files/2025-09/FinCEN-Notice-FMS-508C.pdf)"),
    ("First-time payee", "Most of the money leaves to a payee never paid before", "Payee history",
     "Same FinCEN notice (onward payment to an unrelated account)"),
    ("Several accounts, one customer", "Accounts opened in quick succession, activity added up per customer", "Customer-account link",
     "Several current accounts opened in quick succession: [NCA, Dec 2018](https://www.nationalcrimeagency.gov.uk/who-we-are/publications/250-sars-reporter-booklet-december-2018-1/file)"),
    ("Short-window pass-through", "Share of money leaving within 1 to 5 days, at a threshold below R15's 80%", "None: a new threshold on existing data",
     "Suggested by the results above, not by a source"),
]


def money(x):
    return f"${x:,.0f}"


def rng(r):
    return money(r["lower"]) if r["upper"] - r["lower"] <= EXACT_TOL else f"{money(r['lower'])} – {money(r['upper'])}"


def cut(inherent, r):
    """Percentage reduction against inherent exposure, from the bounds of each."""
    lo, hi = 1 - r["upper"] / inherent["upper"], 1 - r["lower"] / inherent["upper"]
    a, b = f"{max(lo, 0):.0%}", f"{hi:.0%}"
    return b if a == b or r["upper"] - r["lower"] <= EXACT_TOL else f"{a} – {b}"


def write_csv(seg, leaves, days):
    path = f"witness/mule_{seg.lower().replace(' ', '_')}_{leaves}.csv"
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "channel", "amount"])
        for t in witness_transactions(days):
            w.writerow([(datetime.date(YEAR, 1, 1) + datetime.timedelta(days=t.day)).strftime("%d %b"),
                        "OUT" if t.channel == "DOM" else t.channel, f"{t.amount_cents / 100:.2f}"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--window", type=int, default=5, help="episode length in days, arrival day included")
    ap.add_argument("--rules", default=",".join(RULES))
    ap.add_argument("--no-90", action="store_true", help="skip the slow 90-day cases")
    a = ap.parse_args()
    ids, X0, segs = tuple(a.rules.split(",")), a.window, list(SEGMENTS)
    lib = {r["id"]: r for r in library(segs[0])}
    bad_ids = [i for i in ids if i not in lib or lib[i]["type"] in ("amount_zscore", "single_txn")
               or {lib[i].get(k) for k in ("grp", "num", "den")} & {"HR", "HRIN", "FW"}]
    if bad_ids or not 1 <= X0 <= CAP_DAYS:
        raise SystemExit(f"not supported in the mule model: rules {bad_ids or 'ok'}, window {X0} "
                         f"(1 to {CAP_DAYS}). Rules on high-risk wires and single foreign wires are out of scope.")
    wins = sorted(set(WINDOWS) | {X0})
    jobs = {}

    def add(key, seg, rules=ids, X=X0, leaves="all", horizon="episode", fund="any", new=False, mult=1):
        jobs[(seg,) + key] = ((seg,) + key, seg, rules, X, leaves, horizon, fund, new, mult)
    for seg in segs:
        for X in wins:
            for fund in FUNDING:
                add(("inh", X, fund), seg, (), X, fund=fund)
                for lv in ("all", "part"):
                    add(("res", X, lv, fund), seg, X=X, leaves=lv, fund=fund)
            for lv in () if a.no_90 else ("all", "part"):
                add(("90", X, lv), seg, X=X, leaves=lv, horizon="90")
        for lv in ("all", "part"):
            add(("new", lv), seg, leaves=lv, new=True)
            for name, new in (("old", False), ("new", True)):
                add(("long", lv, name), seg, tuple(dict.fromkeys(ids + LONG_RUN)), leaves=lv, new=new)
            for mult in (2, 4, 10):
                add(("mult", lv, mult), seg, leaves=lv, mult=mult)
        for lv, fund in (("all", "any"), ("part", "any"), ("all", "cash")):
            for i in ids:
                add(("drop", i, lv, fund), seg, tuple(x for x in ids if x != i), leaves=lv, fund=fund)
                add(("only", i, lv, fund), seg, (i,), leaves=lv, fund=fund)
    R = {}
    with mp.get_context("spawn").Pool(4) as pool:
        for key, r in pool.imap_unordered(case, jobs.values()):
            R[key] = r
            if key[1] == "90":
                print(key, rng(r), flush=True)

    # consistency: each of these follows from adding or removing constraints
    T, bad = EXACT_TOL, [f"{k}: no verified plan" for k, r in R.items() if r["days"] is None]
    def le(x, y):
        if R[x]["lower"] > R[y]["upper"] + T:
            bad.append(f"{x} exceeds {y}")
    for seg in segs:
        for X in wins:
            for fund in FUNDING:
                le((seg, "res", X, "all", fund), (seg, "res", X, "part", fund))
                le((seg, "res", X, "part", fund), (seg, "inh", X, fund))
            for lv in () if a.no_90 else ("all", "part"):
                le((seg, "res", X, lv, "any"), (seg, "90", X, lv))
        for x, y in zip(wins, wins[1:]):
            for lv in ("all", "part"):
                le((seg, "res", x, lv, "any"), (seg, "res", y, lv, "any"))
        for lv, fund in (("all", "any"), ("part", "any"), ("all", "cash")):
            for i in ids:
                le((seg, "res", X0, lv, fund), (seg, "drop", i, lv, fund))
                le((seg, "res", X0, lv, fund), (seg, "only", i, lv, fund))
        for lv in ("all", "part"):
            le((seg, "long", lv, "old"), (seg, "res", X0, lv, "any"))
            le((seg, "long", lv, "new"), (seg, "new", lv))

    # a plan for a shorter window, or one where all leaves, is also a plan for the looser case, so a
    # better plan (or a tighter upper bound) carries over; done after the checks, which use raw values
    if not a.no_90:
        order = [(X, lv) for X in wins for lv in ("all", "part")]
        for s in segs:
            raw = {o: (R[(s, "90") + o]["lower"], R[(s, "90") + o]["upper"]) for o in order}
            for X, lv in order:
                tighter = [o for o in order if o[0] <= X and (o[1] == lv or lv == "part")]
                looser = [o for o in order if o[0] >= X and (o[1] == lv or lv == "all")]
                R[(s, "90", X, lv)].update(lower=max(raw[o][0] for o in tighter), upper=min(raw[o][1] for o in looser))

    L = []
    w = L.append
    w("# Money mule typology: worst-case undetected exposure\n")
    w(f"**Question:** how much can pass through one mule account, with every dollar out within {X0} days of "
      "arriving, and no alert?\n")
    w("**How to read this.** These are worst cases for a customer who knows every rule and threshold. They are not "
      "expected losses, and say nothing about how likely such a customer is. Thresholds and customer limits are "
      "made up.\n")
    w(f"- **Inherent**: the most the assumed customer limits allow, with no rules.\n- **Residual**: the most that "
      f"passes with the rules on ({', '.join(ids)}).\n- **All leaves**: the mule keeps nothing.\n- **Some stays**: "
      "money may be left behind to avoid a rule; only what leaves in the window is counted.\n")
    w(f"## One {X0}-day episode\n")
    w("| Segment | Inherent | Residual, all leaves | Reduction | Residual, some stays | Reduction |\n|---|---|---|---|---|---|")
    for s in segs:
        h, p, q = R[(s, "inh", X0, "any")], R[(s, "res", X0, "all", "any")], R[(s, "res", X0, "part", "any")]
        w(f"| {s} | {rng(h)} | **{rng(p)}** | {cut(h, p)} | **{rng(q)}** | {cut(h, q)} |")
    w("\nIf the mule is funded by cash only:\n")
    w("| Segment | Inherent | Residual, all leaves | Reduction | Residual, some stays | Reduction |\n|---|---|---|---|---|---|")
    for s in segs:
        h, p, q = R[(s, "inh", X0, "cash")], R[(s, "res", X0, "all", "cash")], R[(s, "res", X0, "part", "cash")]
        w(f"| {s} | {rng(h)} | {rng(p)} | {cut(h, p)} | {rng(q)} | {cut(h, q)} |")
    w("\n## Length of the window\n")
    w("| Segment | Leaves | " + " | ".join(f"{X} day{'s' * (X > 1)}" for X in wins) + " |\n|---|---|" + "---|" * len(wins))
    for s in segs:
        for lv, name in (("all", "all"), ("part", "some stays")):
            w(f"| {s} | {name} | " + " | ".join(rng(R[(s, 'res', X, lv, 'any')]) for X in wins) + " |")
    if not a.no_90:
        w(f"\n## Repeated over {HORIZON} days\n")
        w("Inherent exposure is three times the 30-day inflow limit. Ranges are where the solver ran out of time.\n")
        w("| Segment | Leaves | Inherent | " + " | ".join(f"{X} day{'s' * (X > 1)}" for X in wins) +
          f" | Reduction ({X0} days) |\n|---|---|---|" + "---|" * (len(wins) + 1))
        for s in segs:
            top = SEGMENTS[s]["envelope"]["in_cap"] * HORIZON // CAP_DAYS
            for lv, name in (("all", "all"), ("part", "some stays")):
                w(f"| {s} | {name} | {money(top)} | " + " | ".join(rng(R[(s, '90', X, lv)]) for X in wins) +
                  f" | {cut(dict(upper=top), R[(s, '90', X0, lv)])} |")
    w("\n## Value of each rule\n")
    w(f"One {X0}-day episode. *Added if removed*: how much more could pass without the rule. *On its own*: the "
      "exposure if it were the only rule. A rule that adds $0 but works on its own is backed up by another rule.\n")
    for s in segs:
        w(f"### {s}\n")
        w("| Rule | Name | All leaves: added if removed | On its own | Some stays: added if removed | On its own | Cash only: added if removed | On its own |\n|" + "---|" * 8)
        for i in ids:
            cells = []
            for lv, fund in (("all", "any"), ("part", "any"), ("all", "cash")):
                b, d, o = R[(s, "res", X0, lv, fund)], R[(s, "drop", i, lv, fund)], R[(s, "only", i, lv, fund)]
                h, plus = R[(s, "inh", X0, fund)], d["upper"] - b["upper"]
                cells += ["$0" if plus <= T else f"+{money(plus)}",
                          "no effect" if h["lower"] - o["lower"] <= T else rng(o)]
            w(f"| {i} | {lib[i]['name']} | " + " | ".join(cells) + " |")
        w("")
    w("R05 is checked per calendar month, so an episode that straddles a month end can split its outflow between two "
      "months and avoid it. The rows allow for that.\n")
    w("## How much depends on the assumed customer limits\n")
    w("| Segment | Leaves | Limits as assumed | 2x | 4x | 10x |\n|---|---|---|---|---|---|")
    for s in segs:
        for lv, name in (("all", "all"), ("part", "some stays")):
            w(f"| {s} | {name} | {rng(R[(s, 'res', X0, lv, 'any')])} | " +
              " | ".join(rng(R[(s, "mult", lv, m)]) for m in (2, 4, 10)) + " |")
    w("\nWhere the figure grows with the limits, the customer limits are holding it down, not the rules.\n")
    w("## New account with no history\n")
    w("| Segment | Leaves | Existing account | New account |\n|---|---|---|---|")
    for s in segs:
        for lv, name in (("all", "all"), ("part", "some stays")):
            w(f"| {s} | {name} | {rng(R[(s, 'res', X0, lv, 'any')])} | {rng(R[(s, 'new', lv)])} |")
    w("\nNone of these rules looks at account age. The existing account has past activity but nothing else happening "
      "during the episode.\n")
    w("## Rules on long-run change\n")
    w(f"{' and '.join(LONG_RUN)} compare a month with the previous three. They are not in the mule rule set. This is "
      "what the exposure would be with them added.\n")
    w("| Segment | Leaves | Mule rules only | Plus long-run rules | New account, plus long-run rules |\n|---|---|---|---|---|")
    for s in segs:
        for lv, name in (("all", "all"), ("part", "some stays")):
            w(f"| {s} | {name} | {rng(R[(s, 'res', X0, lv, 'any')])} | {rng(R[(s, 'long', lv, 'old')])} | {rng(R[(s, 'long', lv, 'new')])} |")
    w("")
    w("## Rules a mule programme would have that are missing here\n")
    w("| Rule | Catches | Data needed | Basis |\n|---|---|---|---|")
    for m in MISSING:
        w("| " + " | ".join(m) + " |")
    w("\nLeft out on purpose: rules on long-run change (see above), and rules on high-risk countries and single foreign wires. So wires to and from high-risk "
      "countries are not allowed in the model either.\n")
    w("## Does this measure residual risk?\n")
    w("Partly. It is evidence about one control (transaction monitoring) against one risk. It does not replace the "
      "residual risk rating.\n")
    w("- **EU.** AMLA's final guidelines on business-wide risk assessment (27 November 2026) define residual risk as "
      "the risk a firm \"remains exposed\" to after its policies, procedures, systems and controls, assessed risk by "
      "risk. That matches an exposure per typology. ([AMLA](https://www.amla.europa.eu/document/download/7d7a7071-aa17-4a5d-a726-108047df1a81_en?filename=Final+Report+-+Guidelines+under+10%284%29+AMLR.pdf))\n"
      "- **EU supervisors** score residual risk from an inherent risk score and a control quality score, 1 to 4. "
      "Under that formula controls count for at most half, so the percentage reduction here cannot be used as "
      "that score. ([AMLA, December 2025](https://www.amla.europa.eu/document/download/c8782141-45bf-4ef9-9d66-33e2f90e607e_en))\n"
      "- **US.** FinCEN's April 2026 proposal would require risk assessment processes. No residual risk definition or "
      "final rule was found. ([Federal Register](https://www.federalregister.gov/documents/2026/04/10/2026-07033/anti-money-laundering-and-countering-the-financing-of-terrorism-programs))\n")
    w("These points come from search extracts of the official documents; the full texts could not be opened from "
      "this environment. Check them before quoting.\n")
    w("**Not covered:** likelihood, how many mule accounts exist, alert handling, customer checks and fraud "
      "controls, and several accounts working together.\n")
    w("## Method and checks\n")
    w(f"- The window counts the arrival day. Every start day over {HORIZON} days is considered, including episodes that "
      "straddle a month end.\n"
      f"- Customer limits apply to any {CAP_DAYS} days, stricter than the calendar-month limits in `report.md`; cash stays below $10,000 a day.\n"
      "- Money is matched to outflows oldest first. Episodes are solved on real days, with the upper bound and the "
      "plan within $100.\n- Every plan is replayed through `engine.py`, and its limits and holding time are rechecked separately.\n")
    w("Consistency checks: " + ("all pass." if not bad else "FAILED\n" + "\n".join(f"- {b}" for b in bad)))
    open("mule_report.md", "w").write("\n".join(L) + "\n")
    for s in segs:
        for lv in ("all", "part"):
            if R[(s, "res", X0, lv, "any")]["days"]:
                write_csv(s, lv, R[(s, "res", X0, lv, "any")]["days"])
    print("checks:", bad or "all pass", "-> mule_report.md")


if __name__ == "__main__":
    main()
