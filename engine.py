"""Independent rule engine: evaluates the library on a concrete list of dated transactions.

It shares nothing with the MILP encoding except the rule definitions and calendar in
library.py, so it is the check that a witness really triggers no alert (the role `decide`
plays in the Lean plan), and a first differential test of the encoding.

The engine sees one CASH channel. Whether a deposit counts as a structuring-band deposit
(CASHB) is decided here from its amount, not taken from the model's channel split.
"""
import math
from dataclasses import dataclass

from library import (BAND_LOW, CTR_LIMIT, DAYS, GROUPS, MONTH_DAYS, MONTH_OF_DAY, daily_history,
                     run_days)

# engine-side channel -> the base groups it feeds (cash is classified by amount below)
BASE = {"HR": "HR", "FW": "FW", "DOM": "DOM", "ELEC": "ELEC", "HRIN": "HRIN"}
NAME = {"CASHB": "band deposits"}  # how groups read in escape labels


@dataclass
class Txn:
    day: int            # 0 = 1 January
    channel: str        # HR, FW, DOM, CASH, ELEC, HRIN
    amount_cents: int
    account: int = 1    # which of the customer's accounts
    sender: int = 0     # who sent an electronic credit (0 = not known)

    @property
    def month(self):
        return MONTH_OF_DAY[self.day]


def split_cents(total_cents, n):
    """n amounts summing exactly to total_cents, differing by at most one cent."""
    q, r = divmod(total_cents, n)
    return [q + 1] * r + [q] * (n - r)


def witness_transactions(days):
    """Turn per-day channel totals and counts into individual transactions."""
    txns = []
    for d, row in enumerate(days):
        for c in ("HR", "FW", "DOM", "CASHB", "CASHL", "ELEC", "HRIN"):
            n, cents = row[f"n{c}"], int(round(row[c] * 100))
            if n == 0 or cents == 0:
                continue
            ch = "CASH" if c.startswith("CASH") else c
            txns.extend(Txn(d, ch, a) for a in split_cents(cents, n))
    return txns


def groups_of(t):
    """Every group a transaction belongs to, classifying cash deposits by amount."""
    base = BASE.get(t.channel)
    if base is None:
        base = "CASHB" if BAND_LOW * 100 <= t.amount_cents < CTR_LIMIT * 100 else "CASHL"
    return [g for g, members in GROUPS.items() if base in members]


def evaluate(rules, txns, history, ctr_avoid=True, months=None):
    """Return (alerts, escapes, issues).
    months:  month lengths to use instead of the calendar year (rolling rules must then run daily)
    alerts:  list of (rule_id, period) that fire (period = month index or day index)
    escapes: {rule_id: {condition_label: [periods]}} showing which condition was false
    issues:  envelope breaches found in the transactions"""
    month_len = months or MONTH_DAYS
    n_days = sum(month_len)
    month_start = [sum(month_len[:m]) for m in range(len(month_len))]
    day_tot, day_cnt, day_max = {}, {}, {}
    for t in txns:
        for g in groups_of(t):
            k = (g, t.day)
            day_tot[k] = day_tot.get(k, 0) + t.amount_cents
            day_cnt[k] = day_cnt.get(k, 0) + 1
            day_max[k] = max(day_max.get(k, 0), t.amount_cents)

    def tot(g, days, hist_days=0):  # dollars
        s = sum(day_tot.get((g, d), 0) for d in days) / 100
        return s + hist_days * sum(daily_history(history, c) for c in GROUPS[g])

    def cnt(g, days):
        return sum(day_cnt.get((g, d), 0) for d in days)

    def month_days(m):
        return range(month_start[m], month_start[m] + month_len[m])

    def month_tot(g, m):
        if m < 0:
            return sum(history[c][len(history[c]) + m] for c in GROUPS[g])
        return tot(g, month_days(m))

    issues = []
    if ctr_avoid:
        for d in range(n_days):
            if day_tot.get(("CASH", d), 0) >= CTR_LIMIT * 100:
                issues.append(f"cash of {day_tot[('CASH', d)] / 100:,.2f} on day {d + 1} reaches the CTR limit")

    credits = {}
    for t in txns:
        if t.channel == "ELEC":
            credits.setdefault(t.day, []).append(t)

    alerts, escapes = [], {}
    for r in rules:
        esc = escapes.setdefault(r["id"], {})
        ty = r["type"]
        if r["window"] == "month" or ty in ("single_txn", "amount_growth", "amount_zscore"):
            periods = [(m, list(month_days(m)), 0) for m in range(len(month_len))]
            if ty == "single_txn":
                periods = [(d, [d], 0) for d in range(n_days)]
        else:  # one window per run day, over the W days ending that day
            W = r["window"]
            periods = [(e, list(range(max(0, e - W + 1), min(e, n_days - 1) + 1)), max(0, W - 1 - e))
                       for e in (range(n_days) if months else run_days(r))]
        for key, days, h in periods:
            if ty == "single_txn":
                biggest = max((day_max.get((r["grp"], d), 0) for d in days), default=0) / 100
                conds = {f"no single {r['grp']} txn > {r['X']:,}": biggest > r["X"]}
            elif ty == "amount_count":
                g = NAME.get(r["grp"], r["grp"])
                amount_label = f"no {g}" if r["X"] == 0 else f"{g} total <= {r['X']:,}"
                conds = {amount_label: tot(r["grp"], days, h) > r["X"],
                         f"{g} count < {r['k']}": cnt(r["grp"], days) >= r["k"]}
            elif ty == "amount_share":
                num, den = tot(r["num"], days, h), tot(r["den"], days, h)
                share = num / den if den > 0 else 0.0
                conds = {f"{r['num']} total <= {r['X']:,}": num > r["X"],
                         f"{r['num']} share of {r['den']} <= {r['p']:.0%}": share > r["p"]}
            elif ty == "amount_growth":
                base = sum(month_tot(r["grp"], key - j) for j in range(1, r["lookback"] + 1)) / r["lookback"]
                cur = month_tot(r["grp"], key)
                conds = {f"{r['grp']} total <= {r['X']:,}": cur > r["X"],
                         f"{r['grp']} growth <= {r['g']:.0%} over {r['lookback']}m mean": cur > (1 + r["g"]) * base}
            elif ty == "amount_zscore":
                L = r["lookback"]
                prior = [key - j for j in range(1, L + 1)] if r["baseline"] == "rolling" else \
                        [-j for j in range(1, L + 1)]
                xs = [month_tot(r["grp"], p) for p in prior]
                mean = sum(xs) / L
                sd = math.sqrt(sum((x - mean) ** 2 for x in xs) / (L - 1))
                cur = month_tot(r["grp"], key)
                base = "previous 3 months" if r["baseline"] == "rolling" else "profile"
                conds = {f"{r['grp']} total <= {r['X']:,}": cur > r["X"],
                         f"{r['grp']} <= mean + {r['z']:g} sd ({base})": cur > mean + r["z"] * sd}
            elif ty == "flow_through":
                src, dst = tot(r["src"], days, h), tot(r["dst"], days, h)
                conds = {f"{r[r['x_on']]} total <= {r['X']:,}": tot(r[r["x_on"]], days, h) > r["X"],
                         f"{r['dst']} < {r['p']:.0%} of {r['src']}": dst >= r["p"] * src}
            elif ty in ("sender_count", "sender_share", "sender_total"):  # electronic credits, by sender
                by = {}
                for d in days:
                    for t in credits.get(d, []):
                        by[t.sender] = by.get(t.sender, 0) + t.amount_cents
                total = sum(by.values())
                conds = {f"electronic credits <= {r['X']:,}": total > r["X"] * 100}
                if ty == "sender_total":
                    conds = {f"every sender <= {r['X']:,}": max(by.values(), default=0) > r["X"] * 100}
                elif ty == "sender_count":
                    conds[f"senders < {r['k']}"] = len(by) >= r["k"]
                else:
                    conds[f"largest sender <= {r['p']:.0%}"] = max(by.values(), default=0) > r["p"] * total
            else:
                raise ValueError(ty)
            if all(conds.values()):
                alerts.append((r["id"], key))
            else:
                label = next(k for k, v in conds.items() if not v)
                esc.setdefault(label, []).append(key)
    return alerts, escapes, issues


def evaluate_scoped(rules, txns, history, months=None):
    """Rules with a scope: "account" rules see one account at a time, "customer" rules see them all.
    Returns (rule id, period, account or "customer") for every alert, and the daily cash issues."""
    alerts = []
    for a in sorted({t.account for t in txns}):
        found = evaluate([r for r in rules if r["scope"] == "account"], [t for t in txns if t.account == a], history, months=months)[0]
        alerts += [(i, p, a) for i, p in found]
    found, _, issues = evaluate([r for r in rules if r["scope"] == "customer"], txns, history, months=months)
    return alerts + [(i, p, "customer") for i, p in found], issues
