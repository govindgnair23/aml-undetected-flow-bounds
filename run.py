"""Run the analysis for every segment and write report.md plus witness/<segment>.csv.

For each segment:
  1. B under rules + envelope: a proven upper bound and an engine-verified plan (lower bound)
  2. the same with only the monthly rules, to show what the daily and rolling rules add
  3. whether B is finite from the rules alone (no envelope)
  4. value of each rule (B with that rule removed)
  5. threshold sensitivity (B with each threshold tightened by 10%)
  6. envelope sweep (B as the customer's available inflow changes)
  7. other questions: total sent out, received, deposited in cash (and flow-through)
  8. run schedules: the same questions with the rolling rules run weekly or at month end
  9. standard-deviation rule: rolling against fixed baseline, and other values of z
Every figure is a range [lower, upper]; one number means the two bounds meet.

  python3 run.py                     everything (about 2 hours on 4 cores)
  python3 run.py --skip-sensitivity  headline, questions and schedules only
  python3 run.py --inflow-only       no-envelope inflow table only, updating report.md in place
  python3 run.py --schedules-only    weekly and month-end cases only, updating report.md in place
"""
import copy
import csv
import datetime
import multiprocessing as mp
import os
import sys
import time

from engine import evaluate, witness_transactions
from library import OBJECTIVES, SCHEDULES, SEGMENTS, YEAR, history, library, runs_label, unmonitored
from model import EXACT_TOL, bounds, exact_inflow, inflow_limits, patterns_for, rules_only

SCALE = float(os.environ.get("AML_TIME_SCALE", 1))  # e.g. 0.1 for a quick smoke test
MAIN_TIME = 120 * SCALE   # seconds per solve for the headline results
SENS_TIME = 45 * SCALE    # seconds per solve for sensitivity runs
SENS_PATTERNS = (36, 48)
Q_TIME = 90 * SCALE  # seconds per solve for the other questions and schedules
QUESTIONS = ("HR", "OUT", "IN", "CASH", "HRIN")  # flow-through equals OUT here (see the report)
INFLOW_RO = ("IN", "HRIN")  # inflow questions also asked with no envelope
# (baseline, z) for the standard-deviation study; z None keeps the segment's own value
ZSCORE_CASES = (("none", None), ("fixed", None), ("rolling", 2), ("rolling", 4))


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
    for key in ("X", "k", "p", "g", "z"):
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
            fmt = {"X": lambda v: f"{v:,.0f}", "z": lambda v: f"{v:g}"}.get(key, lambda v: f"{v:.0%}")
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
    elif kind == "question":
        obj, sched = payload
        rules = library(seg, sched)
        res = bounds(rules, env, h, check=checker(rules, seg), time_limit=Q_TIME, threads=1,
                     objective=obj, patterns=patterns_for(obj), block=True)
        return (kind, seg, payload, (res["lower"], res["upper"]))
    elif kind == "zscore":  # the standard-deviation rule with another baseline or z, or without it
        baseline, z = payload
        rules = library(seg, baseline=baseline if baseline != "none" else None)
        if baseline == "none":
            rules = [r for r in rules if r["type"] != "amount_zscore"]
        for r in rules:
            if r["type"] == "amount_zscore" and z is not None:
                r["z"] = z
        res = bounds(rules, env, h, check=checker(rules, seg), time_limit=Q_TIME, threads=1, block=True)
        return (kind, seg, payload, (res["lower"], res["upper"]))
    elif kind == "question_ro":  # an inflow question with no envelope
        res = exact_inflow(rules, h, checker(rules, seg)) if payload == "IN" else None
        if res:
            return (kind, seg, payload, (res["lower"], res["upper"], True))
        res = rules_only(rules, h, check=checker(rules, seg), time_limit=Q_TIME, threads=1,
                         objective=payload, patterns=patterns_for(payload), block=False)
        return (kind, seg, payload, (res["lower"], res["upper"], res["bounded"]))
    elif kind == "rules_only":
        res = rules_only(rules, h, check=checker(rules, seg), **kw)
        return (kind, seg, None, (res["lower"], res["upper"] if res["bounded"] else float("inf")))
    res = bounds(rules, env, h, check=checker(rules, seg), **kw)
    return (kind, seg, payload, (res["lower"], res["upper"]))


def main():
    sensitivity = "--skip-sensitivity" not in sys.argv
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
        write_inflow_witness(seg)
        mo_rules = [r for r in rules if r["window"] == "month"]
        mo = bounds(mo_rules, s["envelope"], h, time_limit=MAIN_TIME, check=checker(mo_rules, seg))
        monthly_only[seg] = (mo["lower"], mo["upper"])
        print(f"{seg}: B in {rng(res['lower'], res['upper'])} (monthly rules only: "
              f"{rng(*monthly_only[seg])}), engine alerts={len(alerts)}, txns={len(txns)} "
              f"[{time.time() - t0:.0f}s]", flush=True)

    # 3-6. sensitivity, in parallel
    jobs = []
    for seg in segs:  # 7-8. other questions, and every question under the other schedules
        for obj in QUESTIONS:
            for sched in SCHEDULES:
                if (obj, sched) != ("HR", "daily"):
                    jobs.append(("question", seg, (obj, sched)))
    for seg in segs:  # 7b. inflow questions with no envelope
        for obj in INFLOW_RO:
            jobs.append(("question_ro", seg, obj))
    for seg in segs:  # 9. standard-deviation rule
        for payload in ZSCORE_CASES:
            jobs.append(("zscore", seg, payload))
    for seg in segs if sensitivity else []:
        jobs.append(("rules_only", seg, None))
        for r in library(seg):
            jobs.append(("drop", seg, r["id"]))
            for label, nr in tighten(r):
                jobs.append(("tighten", seg, (r["id"], label, nr)))
        for m in (0.5, 2, 4, 8):
            jobs.append(("sweep", seg, m))
    print(f"running {len(jobs)} cases...", flush=True)
    # spawn, not fork: HiGHS's thread pool is not fork-safe once the parent has used it
    by = {}
    with mp.get_context("spawn").Pool(4) as pool:
        for i, (kind, seg, key, val) in enumerate(pool.imap_unordered(job, jobs), 1):
            by.setdefault((kind, seg), {})[key] = val
            if i % 10 == 0:
                print(f"  {i}/{len(jobs)} ({time.time() - t0:.0f}s)", flush=True)

    for seg in segs:  # the headline is the (HR, daily) question
        by[("question", seg)][("HR", "daily")] = (main_res[seg]["res"]["lower"], main_res[seg]["res"]["upper"])
    raw = copy.deepcopy(by)  # unclipped values, for the consistency checks
    # Removing a rule or loosening the envelope cannot lower B, and tightening a threshold cannot
    # raise it, so each sensitivity range can be clipped by the headline bounds.
    for seg in segs:
        q = by[("question", seg)]
        for obj in QUESTIONS:  # fewer runs cannot lower B
            dlo = q[(obj, "daily")][0]
            for sched in SCHEDULES:
                vlo, vup = q[(obj, sched)]
                q[(obj, sched)] = (max(vlo or 0, dlo or 0), vup)
    for seg in segs if sensitivity else []:
        lo, up = main_res[seg]["res"]["lower"], main_res[seg]["res"]["upper"]
        for kind in ("drop", "sweep", "rules_only"):
            for key, (vlo, vup) in by[(kind, seg)].items():
                if kind == "sweep" and key < 1:
                    by[(kind, seg)][key] = (vlo, min(vup, up))
                else:
                    by[(kind, seg)][key] = (max(vlo or 0, lo), max(vup, up))
        for key, (vlo, vup) in by[("tighten", seg)].items():
            by[("tighten", seg)][key] = (vlo, min(vup, up))

    write_report(segs, main_res, monthly_only, by, raw, time.time() - t0, sensitivity)
    print(f"done in {time.time() - t0:.0f}s -> report.md")


def write_csv(seg, txns):
    path = os.path.join("witness", seg.lower().replace(" ", "_") + ".csv")
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "channel", "amount"])
        for t in sorted(txns, key=lambda t: (t.day, t.channel)):
            date = datetime.date(YEAR, 1, 1) + datetime.timedelta(days=t.day)
            w.writerow([date.strftime("%d %b"), t.channel, f"{t.amount_cents / 100:.2f}"])


def write_report(segs, main_res, monthly_only, by, raw, secs, sensitivity=True):
    L = []
    w = L.append
    w("# Undetected flow to high-risk jurisdictions: prototype results\n")
    w("Question: over 12 months, how much can one customer in a segment send to high-risk "
      "jurisdictions without any rule in the library alerting?\n")
    lib = library(segs[0])
    n_month = sum(r["window"] == "month" for r in lib)
    n_in = sum(r["id"] >= "R19" for r in lib)
    w(f"The library has {len(lib)} rules: {n_month} evaluated per calendar month or per transaction (one "
      f"of them a standard-deviation rule) and {len(lib) - n_month} daily or rolling-window rules "
      "(structuring, cash velocity, high-risk wire velocity in and out, rapid movement and high-risk "
      f"activity over rolling 7 and 30 days, and a daily outbound spike). {n_in} of them watch inflows "
      "(R19-R23: wires from high-risk jurisdictions, their share of inflow, and growth in total "
      "inflow). Thresholds, envelopes and histories are "
      "illustrative (see `library.py`); `RULES.md` sets each rule's wording beside the model's reading "
      "of it for sign-off.\n")
    w("Each figure is bracketed: the **upper bound** is proven by a relaxed model, the **lower bound** is "
      "a concrete plan replayed transaction by transaction through the independent rule engine "
      "(`engine.py`) with no alert. One number means the two meet (to within "
      f"${EXACT_TOL}, the safety margins kept below each threshold).\n")

    w("## Summary\n")
    w("| Segment | B: all rules | B: monthly rules only | B: rules only, no envelope | Witness alerts | Monthly inflow assumed |")
    w("|---|---|---|---|---|---|")
    for seg in segs:
        m, res = main_res[seg], main_res[seg]["res"]
        ro = by.get(("rules_only", seg), {}).get(None, (None, None))
        w(f"| {seg} | **{rng(res['lower'], res['upper'])}** | {rng(*monthly_only[seg])} | {rng(*ro)} | "
          f"{len(m['alerts'])} | {money(SEGMENTS[seg]['envelope']['in_cap'])} |")
    w("")
    write_questions(w, segs, by)
    write_zscore(w, segs, main_res, by)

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
        w("| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | From HR | HR share of out |")
        w("|---|---|---|---|---|---|---|---|---|---|")
        for t, x in enumerate(res["months"]):
            out = x["HR"] + x["FW"] + x["DOM"]
            share = f"{x['HR'] / out:.0%}" if out else "-"
            w(f"| {t + 1} | {money(x['HR'])} | {x['nHR']} | {money(x['FW'])} | {money(x['DOM'])} | "
              f"{money(x['CASH'])} | {x['nCASHB']} | {money(x['ELEC'])} | {money(x['HRIN'])} | {share} |")
        w("")

        w("### Rule by rule\n")
        w("Escape route: the condition the witness keeps false (months for monthly rules, number of "
          "days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.\n")
        w("| Rule | Name | Window | Escape route | B without rule | Value of rule |")
        w("|---|---|---|---|---|---|")
        drops = by.get(("drop", seg), {})
        for r in library(seg):
            esc = "; ".join(f"{k} ({_periods(v, r)})" for k, v in m["escapes"][r["id"]].items())
            if r["id"] not in drops:
                w(f"| {r['id']} | {r['name']} | {_window(r)} | {esc} | - | - |")
                continue
            dlo, dup = drops[r["id"]]
            w(f"| {r['id']} | {r['name']} | {_window(r)} | {esc} | {rng(dlo, dup)} | {_delta(lo, up, dlo, dup)} |")
        w("")
        if not sensitivity:
            continue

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
        q = by[("question", seg)]
        for obj in QUESTIONS:
            dlo = q[(obj, "daily")][0]
            for sched in SCHEDULES:
                vlo, vup = q[(obj, sched)]
                if vlo is None:
                    bad.append(f"{seg}: {obj} under the {sched} schedule: no verified plan found")
                if dlo is not None and vup < dlo - EXACT_TOL:
                    bad.append(f"{seg}: {obj}: fewer runs ({sched}) give at most {money(vup)} < {money(dlo)}")
            for small, big in (("HR", "OUT"), ("OUT", "IN"), ("CASH", "IN")):
                slo, bup = q[(small, "daily")][0], q[(big, "daily")][1]
                if slo is not None and bup < slo - EXACT_TOL:
                    bad.append(f"{seg}: {small} at least {money(slo)} but {big} at most {money(bup)}")
        z = by[("zscore", seg)]
        main = (main_res[seg]["res"]["lower"], main_res[seg]["res"]["upper"])
        seq = [z[("rolling", 2)], main, z[("rolling", 4)], z[("none", None)]]  # B can only rise
        for (alo, _), (_, bup) in zip(seq, seq[1:]):
            if alo is not None and bup < alo - EXACT_TOL:
                bad.append(f"{seg}: standard-deviation rule: B not monotone in z ({money(alo)} then at most {money(bup)})")
        for key, (vlo, _) in z.items():
            if vlo is None:
                bad.append(f"{seg}: standard-deviation case {key}: no verified plan found")
    for seg in segs if sensitivity else []:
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
      "months, rolling rules on the window ending on each of their run days (daily unless a schedule says "
      "otherwise; runs early next year still see the last days of this year, with no activity assumed after "
      "31 December; windows reaching back before 1 January use the history in `library.py`). Cash deposited in a day stays below $10,000, since a currency transaction "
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


def write_questions(w, segs, by):
    w("## Other questions\n")
    w("The same library and envelope, asked a different question: the most a customer can move "
      "in 12 months, by direction, with no alert. Rolling rules run daily.\n")
    w("| Segment | Sent to high-risk | Sent out in total | Received | Deposited in cash | "
      "Received from high-risk | Inflow envelope (12 months) | Cash envelope (12 months) |")
    w("|---|---|---|---|---|---|---|---|")
    for seg in segs:
        q, e = by[("question", seg)], SEGMENTS[seg]["envelope"]
        w(f"| {seg} | " + " | ".join(rng(*q[(o, "daily")]) for o in QUESTIONS) +
          f" | {money(12 * e['in_cap'])} | {money(12 * e['cash_cap'])} |")
    w("")
    write_inflow(w, segs, {(seg, o): inflow_cell(by[("question_ro", seg)][o]) for seg in segs for o in INFLOW_RO})
    w("- **Flow-through** (the smaller of total in and total out) equals *sent out in total*: the "
      "account starts empty and never goes negative, so every dollar sent out came in first.")
    w("- Where *received* or *deposited in cash* equals the envelope, no rule limits it: the "
      "customer's plausible inflow does, and the bound is only as good as that assumption.\n")

    write_schedules(w, segs, {(seg, obj, s): rng(*v) for seg in segs
                              for (obj, s), v in by[("question", seg)].items()})


def write_schedules(w, segs, cells):
    w("## Run schedules\n")
    w("The same questions with the rolling rules (R12-R16 and R22) evaluated less often, each run over the "
      "same lookback ending on the run day. R17 (one day) still runs daily. The monthly rules do "
      "not change. Days a rule never looks at are listed in `RULES.md`.\n")
    sample = {s: {r["id"]: r for r in library(segs[0], s)} for s in SCHEDULES}
    for s in SCHEDULES:
        unm = {rid: len(unmonitored(r)) for rid, r in sample[s].items() if "runs" in r}
        by_label = {}
        for rid, r in sample[s].items():
            if "runs" in r:
                by_label.setdefault(runs_label(r["runs"]), []).append(rid)
        desc = "; ".join(f"{', '.join(ids)} {lab}" for lab, ids in by_label.items())
        gaps = ", ".join(f"{rid} {n} days" for rid, n in unm.items() if n) or "none"
        w(f"- **{s}**: {desc}. Days not monitored: {gaps}.")
    w("")
    w("| Segment | Question | " + " | ".join(SCHEDULES) + " |")
    w("|---|---|" + "---|" * len(SCHEDULES))
    for seg in segs:
        for obj in QUESTIONS:
            w(f"| {seg} | {OBJECTIVES[obj]} | " + " | ".join(cells[(seg, obj, s)] for s in SCHEDULES) + " |")
    w("")


def inflow_cell(v):
    lo, up, bounded = v
    return rng(lo, up) if bounded else f"at least {money(lo)}, rising with the cap"


def write_inflow(w, segs, cells):
    w("Inflow with no envelope (rules only):\n")
    w("| Segment | " + " | ".join(OBJECTIVES[o].capitalize() for o in INFLOW_RO) + " | Total inflow in month 12 alone |")
    w("|---|" + "---|" * (len(INFLOW_RO) + 1))
    for seg in segs:
        limits = inflow_limits(library(seg), history(seg))
        w(f"| {seg} | " + " | ".join(cells[(seg, o)] for o in INFLOW_RO) +
          f" | {money(float(limits[-1])) if limits else '-'} |")
    w("")
    w("R21 (growth in total inflow) is the only rule that limits how much can come in overall. It allows "
      "each month the larger of X and 2.5 times the average of the previous three, so inflow can compound. "
      "Receiving more in one month only raises the later limits, so taking the maximum every month is "
      "optimal: the total is exact, computed without a solver, and replayed through the engine "
      "(`witness/<segment>_inflow_no_envelope.csv`). The same monthly limits serve as the inflow caps in "
      "every other no-envelope figure, so none of them depends on an assumed cap. The size of these "
      "totals shows how weak a growth rule is on its own, not what a real customer could do.\n")


def write_inflow_witness(seg):
    rules, h = library(seg), history(seg)
    res = exact_inflow(rules, h, checker(rules, seg))
    if res:
        write_csv(seg + " inflow no envelope", witness_transactions(res["days"]))


def inflow_only():
    """Recompute the no-envelope inflow table and replace it in report.md."""
    segs, text = list(SEGMENTS), open("report.md").read()
    i, j = text.index("Inflow with no envelope"), text.index("- **Flow-through**")
    cells = {}
    with mp.get_context("spawn").Pool(4) as pool:
        for _, seg, o, v in pool.imap_unordered(job, [("question_ro", s, o) for s in segs for o in INFLOW_RO]):
            cells[(seg, o)] = inflow_cell(v)
            print(f"{seg} {o}: {v[0]:,.2f} to {v[1]:,.2f}", flush=True)
    for seg in segs:
        write_inflow_witness(seg)
    L = []
    write_inflow(L.append, segs, cells)
    open("report.md", "w").write(text[:i] + "\n".join(L) + "\n" + text[j:])


def schedules_only():
    """Recompute the weekly and month-end cases and replace that section of report.md. The daily
    column does not depend on the other schedules, so it is kept from the existing report."""
    t0, segs = time.time(), list(SEGMENTS)
    text = open("report.md").read()
    i, j = text.index("## Run schedules\n"), text.index("## Standard-deviation rule\n")
    names, cells = {v: k for k, v in OBJECTIVES.items()}, {}
    for line in text[i:j].splitlines():
        col = [c.strip() for c in line.strip("|").split("|")]
        if line.startswith("|") and col[0] in segs:
            cells[(col[0], names[col[1]], "daily")] = col[2]
    jobs = [("question", seg, (obj, s)) for seg in segs for obj in QUESTIONS for s in SCHEDULES if s != "daily"]
    bad = []
    with mp.get_context("spawn").Pool(4) as pool:
        for _, seg, (obj, s), (lo, up) in pool.imap_unordered(job, jobs):
            print(f"{seg} {obj} {s}: {rng(lo, up)} [{time.time() - t0:.0f}s]", flush=True)
            dlo = float(cells[(seg, obj, "daily")].split(" – ")[0].strip("$").replace(",", ""))
            if up < dlo - EXACT_TOL:
                bad.append(f"{seg} {obj} {s}: at most {money(up)} < daily {money(dlo)}")
            cells[(seg, obj, s)] = rng(max(lo or 0, dlo), up)  # fewer runs cannot lower B
    if bad:
        raise SystemExit("inconsistent, report.md not changed:\n" + "\n".join(bad))
    L = []
    write_schedules(L.append, segs, cells)
    open("report.md", "w").write(text[:i] + "\n".join(L) + "\n" + text[j:])
    print(f"done in {time.time() - t0:.0f}s, all consistent -> report.md")


def write_zscore(w, segs, main_res, by):
    r18 = {seg: next(r for r in library(seg) if r["type"] == "amount_zscore") for seg in segs}
    rid = r18[segs[0]]["id"]
    w("## Standard-deviation rule\n")
    w(f"{rid} alerts when a month's wires to high-risk jurisdictions exceed both X and the mean of the "
      "previous 3 months plus z sample standard deviations of those months. As written, the baseline "
      "is **rolling**: the customer's own recent months, which the customer controls. A **fixed** "
      "baseline takes the 3 months before the year instead, like a profile set at onboarding or "
      "review. B is the headline question (sent to high-risk jurisdictions).\n")
    w(f"| Segment | X | Without {rid} | Rolling, z = 2 | Rolling, z = 3 (library) | Rolling, z = 4 | Fixed, z = 3 |")
    w("|---|---|---|---|---|---|---|")
    for seg in segs:
        z = by[("zscore", seg)]
        main = (main_res[seg]["res"]["lower"], main_res[seg]["res"]["upper"])
        w(f"| {seg} | {money(r18[seg]['X'])} | {rng(*z[('none', None)])} | {rng(*z[('rolling', 2)])} | "
          f"**{rng(*main)}** | {rng(*z[('rolling', 4)])} | {rng(*z[('fixed', None)])} |")
    w("")
    w("A rolling baseline can be trained: the customer raises the amount month by month, and each "
      "month stays inside the band set by the months before it. The headline witness for the largest "
      "segment does exactly that:\n")
    seg = segs[-1]
    r, months = r18[seg], main_res[seg]["res"]["months"]
    hist = history(seg)
    series = list(hist["HR"]) + [x["HR"] for x in months]
    off = len(hist["HR"])
    w(f"| Month ({seg}) | To high-risk | Mean of previous 3 | Sd of previous 3 | Alert level: mean + {r['z']:g} sd | Above X? |")
    w("|---|---|---|---|---|---|")
    for m in range(12):
        prev = series[off + m - 3: off + m]
        mean = sum(prev) / 3
        sd = (sum((x - mean) ** 2 for x in prev) / 2) ** 0.5
        cur = series[off + m]
        w(f"| {m + 1} | {money(cur)} | {money(mean)} | {money(sd)} | {money(mean + r['z'] * sd)} | "
          f"{'yes' if cur > r['X'] else 'no'} |")
    w("")
    w("How the bound handles the standard deviation: for 3 months the deviations from their mean lie "
      "in a plane, and the sd is their length divided by the square root of 2. The model measures that "
      "length along 24 directions around the circle. The largest of those measurements never exceeds "
      "the true length (so the witness is a real evasion) and is within cos(7.5°) = 99.1% of it (so the "
      "upper bound divides by that factor and stays proven). A 3-month window is the only one "
      "implemented; longer ones need directions on a sphere.\n")


def _window(r):
    if r["type"] == "single_txn":
        return "each txn"
    if r["window"] == "month":
        return "month"
    win = "day" if r["window"] == 1 else f"{r['window']} days"
    return win if r.get("runs", "daily") == "daily" else f"{win}, {runs_label(r['runs'])}"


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
    if "--schedules-only" in sys.argv:
        schedules_only()
    elif "--inflow-only" in sys.argv:
        inflow_only()
    else:
        main()
