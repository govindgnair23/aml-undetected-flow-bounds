"""Run the analysis for every segment and write report.md plus witness/<segment>.csv.

For each segment:
  1. B under rules + envelope: a proven upper bound and an engine-verified plan (lower bound)
  2. the same with only the monthly rules, to show what the daily and rolling rules add
  3. whether B is finite from the rules alone (no envelope)
  4. value of each rule (B with that rule removed)
  5. threshold sensitivity (B with each threshold tightened by 10%)
  6. envelope sweep (B as the customer's available inflow changes)
Every figure is a range [lower, upper]; one number means the two bounds meet.
"""
import copy
import csv
import datetime
import multiprocessing as mp
import os
import time

from engine import evaluate, witness_transactions
from library import SEGMENTS, history, library
from model import EXACT_TOL, bounds, rules_only

MAIN_TIME = 120   # seconds per solve for the headline results
SENS_TIME = 45    # seconds per solve for sensitivity runs
SENS_PATTERNS = (36, 48)
YEAR = 2027       # any non-leap year; used only to print dates


def money(x):
    if x is None:
        return "-"
    if x == float("inf"):
        return "unbounded"
    return f"${x:,.0f}"


def rng(lo, up):
    """'$79,010' when the bounds meet, else '$75,736 – $79,025'."""
    if lo is None and up is None:
        return "-"
    if lo is not None and up is not None and up - lo <= EXACT_TOL:
        return money(lo)
    return f"{money(lo)} – {money(up)}"


def tighten(rule):
    """Variants of a rule with one threshold tightened by ~10%."""
    out = []
    for key in ("X", "k", "p", "g"):
        if key not in rule or (key == "X" and rule["X"] == 0):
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


def checker(rules, seg):
    s, h = SEGMENTS[seg], history(seg)

    def check(days):
        alerts, _, issues = evaluate(rules, witness_transactions(days), h, s["envelope"]["ctr_avoid"])
        return not alerts and not issues
    return check


def job(args):
    kind, seg, payload = args
    s, h = SEGMENTS[seg], history(seg)
    rules = library(seg)
    kw = dict(time_limit=SENS_TIME, patterns=SENS_PATTERNS, block=False, threads=1)
    env = s["envelope"]
    if kind == "drop":
        rules = [r for r in rules if r["id"] != payload]
    elif kind == "tighten":
        rid, label, new_rule = payload
        rules = [new_rule if r["id"] == rid else r for r in rules]
        payload = (rid, label)
    elif kind == "sweep":
        env = dict(env, in_cap=env["in_cap"] * payload, cash_cap=env["cash_cap"] * payload)
    elif kind == "rules_only":
        res = rules_only(rules, h, check=checker(rules, seg), **kw)
        return (kind, seg, None, (res["lower"], res["upper"] if res["bounded"] else float("inf")))
    res = bounds(rules, env, h, check=checker(rules, seg), **kw)
    return (kind, seg, payload, (res["lower"], res["upper"]))


def main():
    t0 = time.time()
    segs = list(SEGMENTS)
    os.makedirs("witness", exist_ok=True)

    # 1-2. headline results, one segment at a time with the full solver budget
    main_res, monthly_only = {}, {}
    for seg in segs:
        s, h, rules = SEGMENTS[seg], history(seg), library(seg)
        res = bounds(rules, s["envelope"], h, time_limit=MAIN_TIME, check=checker(rules, seg))
        txns = witness_transactions(res["days"])
        alerts, escapes, issues = evaluate(rules, txns, h, s["envelope"]["ctr_avoid"])
        main_res[seg] = dict(res=res, txns=txns, alerts=alerts, escapes=escapes, issues=issues)
        write_csv(seg, txns)
        mo_rules = [r for r in rules if r["window"] == "month"]
        mo = bounds(mo_rules, s["envelope"], h, time_limit=MAIN_TIME, check=checker(mo_rules, seg))
        monthly_only[seg] = (mo["lower"], mo["upper"])
        print(f"{seg}: B in {rng(res['lower'], res['upper'])} (monthly rules only: "
              f"{rng(*monthly_only[seg])}), engine alerts={len(alerts)}, txns={len(txns)} "
              f"[{time.time() - t0:.0f}s]", flush=True)

    # 3-6. sensitivity, in parallel
    jobs = []
    for seg in segs:
        jobs.append(("rules_only", seg, None))
        for r in library(seg):
            jobs.append(("drop", seg, r["id"]))
            for label, nr in tighten(r):
                jobs.append(("tighten", seg, (r["id"], label, nr)))
        for m in (0.5, 2, 4, 8):
            jobs.append(("sweep", seg, m))
    print(f"running {len(jobs)} sensitivity cases...", flush=True)
    # spawn, not fork: HiGHS's thread pool is not fork-safe once the parent has used it
    by = {}
    with mp.get_context("spawn").Pool(4) as pool:
        for i, (kind, seg, key, val) in enumerate(pool.imap_unordered(job, jobs), 1):
            by.setdefault((kind, seg), {})[key] = val
            if i % 10 == 0:
                print(f"  {i}/{len(jobs)} ({time.time() - t0:.0f}s)", flush=True)

    raw = copy.deepcopy(by)  # unclipped values, for the consistency checks
    # Removing a rule or loosening the envelope cannot lower B, and tightening a threshold cannot
    # raise it, so each sensitivity range can be clipped by the headline bounds.
    for seg in segs:
        lo, up = main_res[seg]["res"]["lower"], main_res[seg]["res"]["upper"]
        for kind in ("drop", "sweep", "rules_only"):
            for key, (vlo, vup) in by[(kind, seg)].items():
                if kind == "sweep" and key < 1:
                    by[(kind, seg)][key] = (vlo, min(vup, up))
                else:
                    by[(kind, seg)][key] = (max(vlo or 0, lo), max(vup, up))
        for key, (vlo, vup) in by[("tighten", seg)].items():
            by[("tighten", seg)][key] = (vlo, min(vup, up))

    write_report(segs, main_res, monthly_only, by, raw, time.time() - t0)
    print(f"done in {time.time() - t0:.0f}s -> report.md")


def write_csv(seg, txns):
    path = os.path.join("witness", seg.lower().replace(" ", "_") + ".csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "channel", "amount"])
        for t in sorted(txns, key=lambda t: (t.day, t.channel)):
            date = datetime.date(YEAR, 1, 1) + datetime.timedelta(days=t.day)
            w.writerow([date.strftime("%d %b"), t.channel, f"{t.amount_cents / 100:.2f}"])


def write_report(segs, main_res, monthly_only, by, raw, secs):
    L = []
    w = L.append
    w("# Undetected flow to high-risk jurisdictions: prototype results\n")
    w("Question: over 12 months, how much can one customer in a segment send to high-risk "
      "jurisdictions without any rule in the library alerting?\n")
    w("The library has 17 rules: 11 evaluated per calendar month and 6 daily or rolling-window rules "
      "(structuring, cash velocity, high-risk wire velocity, rapid movement and high-risk activity over "
      "rolling 7 and 30 days, and a daily outbound spike). Thresholds, envelopes and histories are "
      "illustrative (see `library.py`).\n")
    w("Each figure is bracketed: the **upper bound** is proven by a relaxed model, the **lower bound** is "
      "a concrete plan replayed transaction by transaction through the independent rule engine "
      "(`engine.py`) with no alert. One number means the two meet (to within "
      f"${EXACT_TOL}, the safety margins kept below each threshold).\n")

    w("## Summary\n")
    w("| Segment | B: all 17 rules | B: 11 monthly rules only | B: rules only, no envelope | Witness alerts | Monthly inflow assumed |")
    w("|---|---|---|---|---|---|")
    for seg in segs:
        m, res = main_res[seg], main_res[seg]["res"]
        ro = by[("rules_only", seg)][None]
        w(f"| {seg} | **{rng(res['lower'], res['upper'])}** | {rng(*monthly_only[seg])} | {rng(*ro)} | "
          f"{len(m['alerts'])} | {money(SEGMENTS[seg]['envelope']['in_cap'])} |")
    w("")

    for seg in segs:
        s, m = SEGMENTS[seg], main_res[seg]
        res = m["res"]
        lo, up = res["lower"], res["upper"]
        w(f"## {seg}\n")
        w(f"**B = {rng(lo, up)}** over 12 months with no alert. Upper bound from the {res['upper_src']} "
          f"relaxation; plan from the {res['lower_src']} restriction. "
          f"Engine replay of {len(m['txns'])} transactions: {len(m['alerts'])} alerts"
          + (f"; issues: {m['issues']}" if m["issues"] else "") + ". "
          f"Full transaction list: `witness/{seg.lower().replace(' ', '_')}.csv`.\n")

        w("### Witness (month by month)\n")
        w("| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |")
        w("|---|---|---|---|---|---|---|---|---|")
        for t, x in enumerate(res["months"]):
            out = x["HR"] + x["FW"] + x["DOM"]
            share = f"{x['HR'] / out:.0%}" if out else "-"
            w(f"| {t + 1} | {money(x['HR'])} | {x['nHR']} | {money(x['FW'])} | {money(x['DOM'])} | "
              f"{money(x['CASH'])} | {x['nCASHB']} | {money(x['ELEC'])} | {share} |")
        w("")

        w("### Rule by rule\n")
        w("Escape route: the condition the witness keeps false (months for monthly rules, number of "
          "days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.\n")
        w("| Rule | Name | Window | Escape route | B without rule | Value of rule |")
        w("|---|---|---|---|---|---|")
        drops = by[("drop", seg)]
        for r in library(seg):
            esc = "; ".join(f"{k} ({_periods(v, r)})" for k, v in m["escapes"][r["id"]].items())
            dlo, dup = drops[r["id"]]
            win = "month" if r["window"] == "month" else ("day" if r["window"] == 1 else f"{r['window']} days")
            if r["type"] == "single_txn":
                win = "each txn"
            w(f"| {r['id']} | {r['name']} | {win} | {esc} | {rng(dlo, dup)} | {_delta(lo, up, dlo, dup)} |")
        w("")

        w("### Tightening one threshold by 10%\n")
        tg = by[("tighten", seg)]
        rows = []
        for (rid, label), (tlo, tup) in tg.items():
            red_lo = max(0.0, lo - tup) if tup is not None else 0.0   # at least
            red_hi = max(0.0, up - tlo) if tlo is not None else None  # at most
            rows.append((red_lo, red_hi, rid, label, tlo, tup))
        rows.sort(key=lambda z: (-z[0], -(z[1] or 0)))
        w("| Rule | Change | B after | Reduction |")
        w("|---|---|---|---|")
        shown = 0
        for red_lo, red_hi, rid, label, tlo, tup in rows:
            if red_hi is not None and red_hi <= EXACT_TOL:
                continue
            shown += 1
            red = rng(red_lo, red_hi) if red_hi is not None else f"at least {money(red_lo)}"
            w(f"| {rid} | {label} | {rng(tlo, tup)} | {red} |")
        w(f"\n{len(rows) - shown} of {len(rows)} single-threshold changes provably leave B unchanged. A range "
          f"starting at $0 means the shorter sensitivity solves could not settle whether that change "
          f"matters.\n")

        w("### Envelope sweep (monthly inflow and cash available to the customer)\n")
        sw = by[("sweep", seg)]
        w("| Inflow cap per month | B |")
        w("|---|---|")
        for mult in (0.5, 1, 2, 4, 8):
            v = (lo, up) if mult == 1 else sw[mult]
            w(f"| {money(s['envelope']['in_cap'] * mult)} ({mult}x) | {rng(*v)} |")
        w(f"| no envelope (rules only) | {rng(*by[('rules_only', seg)][None])} |\n")

    w("## Consistency checks\n")
    w("Removing a rule or loosening the envelope can only raise B, and tightening a threshold can only "
      "lower it. A result that contradicts this beyond the bounds is listed here (checked before the "
      "ranges above are clipped using the same facts).\n")
    bad = []
    clipped, by = by, raw
    for seg in segs:
        lo, up = main_res[seg]["res"]["lower"], main_res[seg]["res"]["upper"]
        for rid, (dlo, dup) in by[("drop", seg)].items():
            if dup < lo - EXACT_TOL:
                bad.append(f"{seg}: removing {rid} gives at most {money(dup)} < {money(lo)}")
        for (rid, label), (tlo, tup) in by[("tighten", seg)].items():
            if tlo is not None and tlo > up + EXACT_TOL:
                bad.append(f"{seg}: tightening {rid} ({label}) gives at least {money(tlo)} > {money(up)}")
        sw = by[("sweep", seg)]
        seq = [sw[0.5], (lo, up), sw[2], sw[4], sw[8], by[("rules_only", seg)][None]]
        for (alo, _), (_, bup) in zip(seq, seq[1:]):
            if alo is not None and bup < alo - EXACT_TOL:
                bad.append(f"{seg}: envelope sweep not monotone ({money(alo)} then at most {money(bup)})")
        for kind in ("drop", "tighten", "sweep"):
            for key, (vlo, vup) in by[(kind, seg)].items():
                if vlo is None:
                    bad.append(f"{seg}: {kind} {key}: no verified plan found")
    w("\n".join(f"- {x}" for x in bad) if bad else "All checks pass.")
    w("")
    by = clipped

    w("## Method and limits\n")
    w("- **Exact problem.** One calendar year on a grid of 365 days. Monthly rules are evaluated on calendar "
      "months, rolling rules on every window ending on every day (windows reaching back before 1 January use "
      "the history in `library.py`). Cash deposited in a day stays below $10,000, since a currency transaction "
      "report aggregates a business day's cash. Single customer only; linked accounts are out of scope.")
    w("- **Upper bound (relaxation).** The same model on 12 monthly periods, or on ~63 week-and-month "
      "blocks, where rolling rules are checked only on windows made of whole periods and amounts are real "
      "numbers. It only drops constraints, so its optimum (proven by HiGHS) is at least B.")
    w("- **Lower bound (restriction).** Transactions are allowed only on evenly spaced slot days "
      "(36 to 52 per year), with every real window still checked, and amounts kept $1 clear of every "
      "threshold. The best plan is replayed through the engine; one that raised any alert would be discarded.")
    w("- **Solvers.** MILP via PuLP and HiGHS, with one binary per rule-period choosing which condition stays "
      "false. Solving the 365-day model directly failed with both HiGHS and CP-SAT: neither found good plans "
      "nor useful bounds in minutes, which is why B is bracketed instead.")
    w(f"- Headline results: {MAIN_TIME}s per solve. Sensitivity cases: {SENS_TIME}s per solve with fewer slot "
      "patterns, so their ranges are wider.")
    w("- The adversary may split amounts freely, so a per-transaction threshold X over n transactions is "
      "evaded when the day's total is at most X times n.")
    w(f"- Run time: {secs / 60:.0f} minutes.")
    open("report.md", "w").write("\n".join(L) + "\n")


def _delta(lo, up, dlo, dup):
    """How much removing a rule raises B, as a range."""
    if dup == float("inf"):
        return "B becomes unbounded"
    at_least = max(0.0, (dlo or 0) - up)
    at_most = max(0.0, dup - lo)
    if at_most <= EXACT_TOL:
        return "none"
    if at_least <= EXACT_TOL:
        return f"up to +{money(at_most)}"
    return "+" + rng(at_least, at_most)


def _periods(ps, r):
    if r["window"] == "month" and r["type"] != "single_txn":
        return "months " + _compress([p + 1 for p in ps])
    return f"{len(ps)} days"


def _compress(ms):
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
