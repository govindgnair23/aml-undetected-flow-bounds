"""Independent rule engine: evaluates the library on a concrete list of transactions.

It shares nothing with the MILP encoding except the rule definitions in library.py, so it acts
as the check that a witness really triggers no alert (the role `decide` plays in the Lean plan),
and as a first differential test of the encoding.
"""
from dataclasses import dataclass

from library import GROUPS, CTR_LIMIT


@dataclass
class Txn:
    month: int
    day: int
    channel: str
    amount_cents: int


def split_cents(total_cents, n):
    """n amounts summing exactly to total_cents, differing by at most one cent."""
    q, r = divmod(total_cents, n)
    return [q + 1] * r + [q] * (n - r)


def witness_transactions(months):
    txns = []
    for t, m in enumerate(months):
        for c in ("HR", "FW", "DOM", "CASH", "ELEC"):
            n, cents = m[f"n{c}"], int(round(m[c] * 100))
            if n == 0 or cents == 0:
                continue
            for i, a in enumerate(split_cents(cents, n)):
                txns.append(Txn(t, 1 + (i * 28) // n, c, a))
    return txns


def evaluate(rules, txns, history, horizon, ctr_avoid=True):
    """Return (alerts, escapes, issues).
    alerts:  list of (rule_id, month) that fire
    escapes: {rule_id: {condition_label: months}} showing which condition was false
    issues:  envelope breaches found in the transactions (e.g. CTR-size cash)"""
    # monthly totals in dollars and counts, from the transactions only
    tot = {(c, t): 0 for c in GROUPS for t in range(horizon)}
    cnt = dict(tot)
    mx = dict(tot)
    for x in txns:
        for g, members in GROUPS.items():
            if x.channel in members:
                tot[(g, x.month)] += x.amount_cents
                cnt[(g, x.month)] += 1
                mx[(g, x.month)] = max(mx[(g, x.month)], x.amount_cents)

    def S(g, t):  # dollars
        if t < 0:
            return sum(history[c][len(history[c]) + t] for c in GROUPS[g])
        return tot[(g, t)] / 100

    alerts, escapes, issues = [], {}, []
    if ctr_avoid:
        for x in txns:
            if x.channel == "CASH" and x.amount_cents >= CTR_LIMIT * 100:
                issues.append(f"cash txn of {x.amount_cents/100:,.2f} in month {x.month+1} reaches CTR limit")

    for r in rules:
        esc = escapes.setdefault(r["id"], {})
        for t in range(horizon):
            ty = r["type"]
            if ty == "single_txn":
                conds = {f"no single {r['grp']} txn > {r['X']:,}": mx[(r["grp"], t)] / 100 > r["X"]}
            elif ty == "amount_count":
                conds = {f"{r['grp']} total <= {r['X']:,}": S(r["grp"], t) > r["X"],
                         f"{r['grp']} count < {r['k']}": cnt[(r["grp"], t)] >= r["k"]}
            elif ty == "amount_share":
                num, den = S(r["num"], t), S(r["den"], t)
                share = num / den if den > 0 else 0.0
                conds = {f"{r['num']} total <= {r['X']:,}": num > r["X"],
                         f"{r['num']} share of {r['den']} <= {r['p']:.0%}": share > r["p"]}
            elif ty == "amount_growth":
                base = sum(S(r["grp"], t - j) for j in range(1, r["lookback"] + 1)) / r["lookback"]
                cur = S(r["grp"], t)
                conds = {f"{r['grp']} total <= {r['X']:,}": cur > r["X"],
                         f"{r['grp']} growth <= {r['g']:.0%} over {r['lookback']}m mean": cur > (1 + r["g"]) * base}
            elif ty == "flow_through":
                src, dst = S(r["src"], t), S(r["dst"], t)
                conds = {f"{r[r['x_on']]} total <= {r['X']:,}": S(r[r["x_on"]], t) > r["X"],
                         f"{r['dst']} < {r['p']:.0%} of {r['src']}": dst >= r["p"] * src}
            else:
                raise ValueError(ty)
            if all(conds.values()):
                alerts.append((r["id"], t))
            else:
                # label the month by the first condition that is false (the escape route used)
                label = next(k for k, v in conds.items() if not v)
                esc.setdefault(label, []).append(t + 1)
    return alerts, escapes, issues
