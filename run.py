"""Run the analysis for every segment and write report.md.

For each segment:
  1. B under rules + envelope, with the least-cover witness, checked by the independent engine
  2. whether B is finite from the rules alone (no envelope)
  3. marginal value of each rule (B with that rule removed)
  4. threshold sensitivity (B with each threshold tightened by 10%)
  5. envelope sweep (B as the customer's available inflow changes)
"""
import copy
import time
import multiprocessing as mp

from engine import evaluate, witness_transactions
from library import HORIZON, SEGMENTS, library
from model import max_undetected, rules_only


def money(x):
    return "unbounded" if x is None else f"${x:,.0f}"


def tighten(rule):
    """Variants of a rule with one threshold tightened by ~10%."""
    out = []
    for key in ("X", "k", "p", "g"):
        if key not in rule:
            continue
        r = copy.deepcopy(rule)
        if key == "k":
            if r["k"] <= 1:
                continue
            r["k"] -= 1
            label = f"k {rule['k']} -> {r['k']}"
        else:
            r[key] = rule[key] * 0.9
            fmt = (lambda v: f"{v:,.0f}") if key == "X" else (lambda v: f"{v:.0%}")
            label = f"{key} {fmt(rule[key])} -> {fmt(r[key])}"
        out.append((label, r))
    return out


def job(args):
    kind, seg, payload = args
    s = SEGMENTS[seg]
    rules = library(seg)
    if kind == "drop":
        rid = payload
        res = max_undetected([r for r in rules if r["id"] != rid], s["envelope"], s["history"], min_cover=False)
        return (kind, seg, rid, (res.get("B"), res.get("proven")))
    if kind == "tighten":
        rid, label, new_rule = payload
        rs = [new_rule if r["id"] == rid else r for r in rules]
        res = max_undetected(rs, s["envelope"], s["history"], min_cover=False)
        return (kind, seg, (rid, label), (res.get("B"), res.get("proven")))
    if kind == "sweep":
        mult = payload
        env = dict(s["envelope"])
        env["in_cap"] *= mult
        env["cash_cap"] *= mult
        res = max_undetected(rules, env, s["history"], min_cover=False)
        return (kind, seg, mult, (res.get("B"), res.get("proven")))
    if kind == "cbc":
        res = max_undetected(rules, s["envelope"], s["history"], min_cover=False, solver="cbc")
        return (kind, seg, None, (res.get("B"), res.get("proven")))
    if kind == "rules_only":
        ro = rules_only(rules, s["history"])
        return (kind, seg, None, ro)
    raise ValueError(kind)


def main():
    t0 = time.time()
    segs = list(SEGMENTS)

    # 1. main witness (sequential: these use the slower least-cover pass)
    main_res = {}
    for seg in segs:
        s = SEGMENTS[seg]
        rules = library(seg)
        res = max_undetected(rules, s["envelope"], s["history"])
        txns = witness_transactions(res["months"])
        alerts, escapes, issues = evaluate(rules, txns, s["history"], HORIZON, s["envelope"]["ctr_avoid"])
        main_res[seg] = dict(res=res, txns=txns, alerts=alerts, escapes=escapes, issues=issues)
        print(f"{seg}: B={money(res.get('B'))}, engine alerts={len(alerts)}, txns={len(txns)}", flush=True)

    # 2-5. everything else in parallel
    jobs = []
    for seg in segs:
        jobs.append(("rules_only", seg, None))
        jobs.append(("cbc", seg, None))
        for r in library(seg):
            jobs.append(("drop", seg, r["id"]))
            for label, nr in tighten(r):
                jobs.append(("tighten", seg, (r["id"], label, nr)))
        for m in (0.5, 2, 4, 8):
            jobs.append(("sweep", seg, m))
    print(f"running {len(jobs)} solves...", flush=True)
    jobs.sort(key=lambda j: j[0] != "rules_only")  # slowest kind first
    # spawn, not fork: HiGHS's thread pool is not fork-safe once the parent has used it
    with mp.get_context("spawn").Pool(4) as pool:
        results = []
        for i, r in enumerate(pool.imap_unordered(job, jobs), 1):
            results.append(r)
            if i % 10 == 0:
                print(f"  {i}/{len(jobs)} ({time.time() - t0:.0f}s)", flush=True)
    by, unproven = {}, []
    for kind, seg, key, val in results:
        if kind == "rules_only":
            ok = val["proven"]
        else:
            val, ok = val
        by.setdefault((kind, seg), {})[key] = val
        if not ok:
            unproven.append(f"{seg}: {kind} {key if not isinstance(key, tuple) else ' '.join(key)}")
    for seg in segs:
        if not main_res[seg]["res"].get("proven"):
            unproven.append(f"{seg}: headline B")
    by["unproven"] = unproven

    write_report(segs, main_res, by, time.time() - t0)
    print(f"done in {time.time() - t0:.0f}s -> report.md")


def write_report(segs, main_res, by, secs):
    L = []
    w = L.append
    w("# Undetected flow to high-risk jurisdictions: prototype results\n")
    w("Question: over 12 months, how much can one customer in a segment send to high-risk "
      "jurisdictions without any rule in the library alerting?\n")
    w("Thresholds, envelopes and histories are illustrative (see `library.py`). "
      "Every witness below was replayed as individual transactions through the independent rule engine "
      "(`engine.py`).\n")

    w("## Summary\n")
    w("| Segment | B: rules + envelope | Second solver (CBC) | B: rules only | Witness alerts in engine | Monthly inflow assumed |")
    w("|---|---|---|---|---|---|")
    for seg in segs:
        m = main_res[seg]
        ro = by[("rules_only", seg)][None]
        cbc = by[("cbc", seg)][None]
        agree = ("agrees" if cbc is not None and abs(cbc - m['res']['B']) <= 1e-4 * m['res']['B'] + 5
                 else f"differs: {money(cbc)}")
        w(f"| {seg} | **{money(m['res']['B'])}** | {agree} | {money(ro['B'])} | {len(m['alerts'])} | "
          f"{money(SEGMENTS[seg]['envelope']['in_cap'])} |")
    w("")

    for seg in segs:
        s = SEGMENTS[seg]
        m = main_res[seg]
        res = m["res"]
        B = res["B"]
        w(f"## {seg}\n")
        w(f"**B = {money(B)}** over 12 months with no alert. "
          f"Least cover needed: {money(sum(x['CASH'] + x['ELEC'] for x in res['months']))} of inflows. "
          f"Engine replay of {len(m['txns'])} transactions: {len(m['alerts'])} alerts"
          + (f"; issues: {m['issues']}" if m["issues"] else "") + ".\n")

        w("### Witness (month by month)\n")
        w("| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Electronic in | HR share of out |")
        w("|---|---|---|---|---|---|---|---|")
        for t, x in enumerate(res["months"]):
            out = x["HR"] + x["FW"] + x["DOM"]
            share = f"{x['HR'] / out:.0%}" if out else "-"
            w(f"| {t + 1} | {money(x['HR'])} | {x['nHR']} | {money(x['FW'])} | {money(x['DOM'])} | "
              f"{money(x['CASH'])} | {money(x['ELEC'])} | {share} |")
        w("")

        w("### Rule by rule\n")
        w("Escape route: the condition the witness keeps false, and in which months. "
          "Value of rule: how much B rises if the rule is removed.\n")
        w("| Rule | Name | Escape route (months) | B without rule | Value of rule |")
        w("|---|---|---|---|---|")
        drops = by[("drop", seg)]
        for r in library(seg):
            esc = "; ".join(f"{k} ({_months(v)})" for k, v in m["escapes"][r["id"]].items())
            bd = drops[r["id"]]
            val = "-" if bd is None else (f"+{money(bd - B)}" if bd - B > 1 else "none")
            w(f"| {r['id']} | {r['name']} | {esc} | {money(bd)} | {val} |")
        w("")

        w("### Tightening one threshold by 10%\n")
        tg = by[("tighten", seg)]
        rows = sorted(((B - v if v is not None else None, k) for k, v in tg.items()),
                      key=lambda z: -(z[0] or 0))
        w("| Rule | Change | B after | Reduction |")
        w("|---|---|---|---|")
        for red, (rid, label) in rows:
            if red is None or red < 1:
                continue
            w(f"| {rid} | {label} | {money(B - red)} | {money(red)} ({red / B:.1%}) |")
        n_zero = sum(1 for red, _ in rows if red is not None and red < 1)
        w(f"\n{n_zero} of {len(rows)} single-threshold changes leave B unchanged.\n")

        w("### Envelope sweep (monthly inflow and cash available to the customer)\n")
        sw = by[("sweep", seg)]
        w("| Inflow cap per month | B |")
        w("|---|---|")
        pts = sorted([(0.5, sw[0.5]), (1, B), (2, sw[2]), (4, sw[4]), (8, sw[8])])
        for mult, b in pts:
            w(f"| {money(s['envelope']['in_cap'] * mult)} ({mult}x) | {money(b)} |")
        ro = by[("rules_only", seg)][None]
        w(f"| no envelope (rules only) | {money(ro['B'])} |\n")

    w("## Consistency checks\n")
    w("Removing a rule or loosening the envelope can only raise B, and tightening a threshold can only "
      "lower it. Any solve that breaks this is listed here.\n")
    bad = []
    for seg in segs:
        B = main_res[seg]["res"]["B"]
        tol = 1e-4 * B + 5
        for rid, v in by[("drop", seg)].items():
            if v is None or v < B - tol:
                bad.append(f"{seg}: removing {rid} gives {money(v)} < B")
        for (rid, label), v in by[("tighten", seg)].items():
            if v is None or v > B + tol:
                bad.append(f"{seg}: tightening {rid} ({label}) gives {money(v)} > B")
        sw = by[("sweep", seg)]
        seq = [sw[0.5], B, sw[2], sw[4], sw[8], by[("rules_only", seg)][None]["B"]]
        for a, b in zip(seq, seq[1:]):
            if a is None or (b is not None and b < a - tol):
                bad.append(f"{seg}: envelope sweep not monotone ({money(a)} then {money(b)})")
    w("\n".join(f"- {x}" for x in bad) if bad else "All checks pass.")
    w("")
    w("Solves that hit the time limit (value is the best found, so a lower bound on the true B):\n")
    w("\n".join(f"- {x}" for x in by["unproven"]) if by["unproven"] else "None: every B is proven optimal to within 0.01%.")
    w("")

    w("## Method and limits\n")
    w("- MILP (PuLP + HiGHS). One binary per rule-month chooses which condition stays false; "
      "big-M values come from variable bounds. Passes: maximise B, then minimise inflow holding B, "
      "then fix integers and re-solve the LP. Each headline B is re-solved with a second MILP solver (CBC). "
      "Optimality gap 0.01%, 60s limit per pass.")
    w("- \"Rules only\" re-solves with a $10M and a $20M monthly inflow cap; B is reported finite only "
      "if it is the same at both.")
    w("- Monthly granularity: rules are evaluated on calendar months, so daily or rolling-window rules "
      "are not yet modelled. Single customer only; linked accounts are out of scope.")
    w("- The adversary may split amounts freely, so a per-transaction threshold X over n transactions is "
      "evaded when the total is at most X times n.")
    w("- Amounts stay $1 below each threshold so that rounding to cents cannot trip a rule; B is tight "
      "to within a few dollars.")
    w(f"- Run time: {secs:.0f}s.")
    open("report.md", "w").write("\n".join(L) + "\n")


def _months(ms):
    """Compress [1,2,3,5] into '1-3, 5'."""
    out, i = [], 0
    while i < len(ms):
        j = i
        while j + 1 < len(ms) and ms[j + 1] == ms[j] + 1:
            j += 1
        out.append(f"{ms[i]}" if i == j else f"{ms[i]}-{ms[j]}")
        i = j + 1
    return ", ".join(out)


if __name__ == "__main__":
    main()
