"""Write RULES.md: the rule sign-off table.

The bound is only as good as the encoding of each rule, so before any solve a person should
check, rule by rule, that the model reads the rule the way the bank wrote it. For each rule the
table puts side by side:
  - the source wording (as in the bank's scenario documentation),
  - the model's reading (the exact condition encoded),
  - the window and run schedule, with the days of the year no run looks at,
  - the points the wording leaves open, which the person must confirm.
"""
from library import (ASSUMPTIONS, SCHEDULES, SEGMENTS, date_of, library, reading, runs_label,
                     unmonitored)

SEGMENT = "Retail"  # thresholds shown in the main table; the others follow it


def window_label(r):
    if r["type"] == "single_txn":
        return "each transaction"
    if r["window"] == "month":
        return "calendar month"
    return "1 day" if r["window"] == 1 else f"{r['window']} days"


def gaps(days):
    """Unmonitored days as date ranges, e.g. '1-24 Jan, 1-21 Feb'."""
    if not days:
        return "none"
    runs, start = [], days[0]
    for a, b in zip(days, days[1:] + [None]):
        if b != a + 1:
            runs.append((start, a))
            start = b
    parts = []
    for a, b in runs:
        da, db = date_of(a), date_of(b)
        if a == b:
            parts.append(da.strftime("%-d %b"))
        elif da.month == db.month:
            parts.append(f"{da.day}-{db.strftime('%-d %b')}")
        else:
            parts.append(f"{da.strftime('%-d %b')} - {db.strftime('%-d %b')}")
    if len(parts) > 4:
        return f"{len(days)} days: " + ", ".join(parts[:3]) + f", ... ({len(parts)} gaps)"
    return f"{len(days)} days: " + ", ".join(parts)


def main():
    L = []
    w = L.append
    w("# Rule sign-off\n")
    w("Every bound in `report.md` assumes the model reads each rule the way the bank wrote it. "
      "Check each row: the source wording, the condition the model encodes (an alert fires only "
      "when every condition holds), when the rule runs, and the open points. A rule that is "
      "misread gives a bound for a different library.\n")
    w(f"Thresholds shown are the {SEGMENT} segment's; the other segments use the same wording "
      "with the thresholds listed at the end.\n")
    w("## Rules (schedule: daily)\n")
    w("| Rule | Source wording | Model reading | Window | Runs | Days not monitored | To confirm | Signed off |")
    w("|---|---|---|---|---|---|---|---|")
    for r in library(SEGMENT):
        runs = runs_label(r["runs"]) if "runs" in r else (
            "daily" if r["type"] == "single_txn" else "end of each month")
        w(f"| {r['id']} | {r['text']} | `{reading(r)}` | {window_label(r)} | {runs} | "
          f"{gaps(unmonitored(r))} | {ASSUMPTIONS[r['type']]} | [ ] |")
    w("")
    w("Throughout: amounts are compared in dollars and cents; a customer is a single account "
      "(linked accounts are out of scope); cash deposited in one day stays below the $10,000 "
      "currency transaction report limit when the segment's envelope says so; windows reaching "
      "back before 1 January use the customer's history.\n")

    w("## Run schedules compared\n")
    w("A rolling rule looks only at the days its runs cover. When the lookback is shorter than "
      "the time between runs, some days are never looked at, and activity on them is invisible "
      "to that rule. `report.md` gives B under each schedule.\n")
    w("| Schedule | Rule | Runs | Window | Days not monitored |")
    w("|---|---|---|---|---|")
    for name in SCHEDULES:
        for r in library(SEGMENT, name):
            if "runs" not in r:
                continue
            w(f"| {name} | {r['id']} | {runs_label(r['runs'])} | {window_label(r)} | {gaps(unmonitored(r))} |")
    w("")

    w("## Thresholds by segment\n")
    segs = list(SEGMENTS)
    w("| Rule | " + " | ".join(segs) + " |")
    w("|---|" + "---|" * len(segs))
    libs = {s: {r["id"]: r for r in library(s)} for s in segs}
    for rid in libs[SEGMENT]:
        w(f"| {rid} | " + " | ".join(f"`{reading(libs[s][rid])}`" for s in segs) + " |")
    w("")
    open("RULES.md", "w").write("\n".join(L) + "\n")
    print("wrote RULES.md")


if __name__ == "__main__":
    main()
