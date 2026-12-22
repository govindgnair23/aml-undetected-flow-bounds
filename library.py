"""Rule library and customer-segment envelopes.

Every rule is data: a type, a window and thresholds. Two independent consumers read it:
  model.py  - encodes each rule as MILP constraints (what the adversary must keep false)
  engine.py - evaluates each rule on a concrete list of transactions (the "production engine" stand-in)

Thresholds are illustrative, not any vendor's defaults. The rule types follow
scenarios that recur in public practitioner and regulator material: large
wires to high-risk jurisdictions, high-risk geography activity, significant
change, rapid movement of funds, cash structuring, funnel accounts.

Time is a grid of days over one calendar year (365 days). A rule's `window` is either
"month" (evaluated once per calendar month) or an integer W (evaluated on each run day over
the W days ending that day; W=1 is a daily rule). Run days come from the rule's `runs`
schedule: daily unless one of SCHEDULES says otherwise.

Channels (per day, per customer):
  HR     outbound wires to high-risk jurisdictions
  FW     outbound wires to other foreign jurisdictions
  DOM    domestic outbound payments
  CASHB  cash deposits inside the structuring band [BAND_LOW, CTR_LIMIT)
  CASHL  cash deposits below BAND_LOW
  ELEC   inbound electronic credits (ACH, domestic and other foreign wires, P2P)
  HRIN   inbound wires from high-risk jurisdictions
The cash split exists only so the MILP can count deposits in the band; the engine sees one
CASH channel and classifies each deposit by its amount.
Derived groups:
  OUT = HR + FW + DOM    INTL = HR + FW    CASH = CASHB + CASHL    IN = CASH + ELEC + HRIN
"""

GROUPS = {
    "HR": ["HR"], "FW": ["FW"], "DOM": ["DOM"], "ELEC": ["ELEC"], "HRIN": ["HRIN"],
    "CASHB": ["CASHB"], "CASHL": ["CASHL"], "CASH": ["CASHB", "CASHL"],
    "OUT": ["HR", "FW", "DOM"],
    "INTL": ["HR", "FW"],
    "IN": ["CASHB", "CASHL", "ELEC", "HRIN"],
}
OUT_CH = ["HR", "FW", "DOM"]
IN_CH = ["CASHB", "CASHL", "ELEC", "HRIN"]
CHANNELS = OUT_CH + IN_CH

MONTH_DAYS = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]  # a non-leap calendar year
DAYS = sum(MONTH_DAYS)
MONTH_OF_DAY = [m for m, n in enumerate(MONTH_DAYS) for _ in range(n)]
MONTH_START = [sum(MONTH_DAYS[:m]) for m in range(12)]
BAND_LOW = 8_000  # lower edge of the structuring band; the upper edge is CTR_LIMIT

# Rule types (alert when ALL listed conditions are true, evaluated per calendar month):
#   single_txn    : any single txn in `grp` > X
#   amount_count  : sum(grp) > X  AND  count(grp) >= k
#   amount_share  : sum(num) > X  AND  sum(num)/sum(den) > p
#   amount_growth : sum(grp) > X  AND  sum(grp) > (1+g) * mean(sum(grp) over prior `lookback` months)
#   amount_zscore : sum(grp) > X  AND  sum(grp) > mean + z * sd of the baseline months (sample sd);
#                   baseline "rolling" = the previous `lookback` months (the customer's own recent
#                   activity, which they control), "fixed" = the `lookback` months before the
#                   horizon (a profile set at the start of the year)
#   flow_through  : sum(x_on) > X AND  sum(dst) >= p * sum(src)      (x_on is "src" or "dst")
# Window: "month" unless the rule sets `window` to a number of days (rolling). amount_growth and
# amount_zscore are monthly only. single_txn looks at each transaction, so its window does not matter.
# Run schedule (rolling rules only, field `runs`): the days on which the rule is evaluated, each
# time over the W days ending on that day (that day included):
#   "daily"            every day
#   ("weekly", "Mon")  every Monday
#   ("monthly", 15)    the 15th of every month; ("monthly", "last") the last day of every month
# Runs early in the next year still see the last days of this one (with no activity after the
# horizon), so activity at the end of the year is not free.
# Counts over a group are counts of transactions; "CASHB" counts cash deposits in the band.

def _rules(t):
    """t: dict of per-segment thresholds keyed by rule id. `text` is the rule as a bank would
    write it in its scenario documentation; the model reads the structured fields, and the
    sign-off table (RULES.md) puts the two side by side for a person to approve."""
    def m(x):
        return f"${x:,.0f}"

    def pc(x):
        return f"{x:.0%}"
    return [
        dict(id="R01", name="Large single wire to high-risk jurisdiction", type="single_txn",
             grp="HR", X=t["R01"],
             text=f"Any outgoing wire to a high-risk jurisdiction above {m(t['R01'])}."),
        dict(id="R02", name="High-risk geography activity", type="amount_count",
             grp="HR", X=t["R02"][0], k=t["R02"][1],
             text=f"Wires to high-risk jurisdictions in a calendar month total more than {m(t['R02'][0])} "
                  f"across {t['R02'][1]} or more wires."),
        dict(id="R03", name="Concentration of outflows to high-risk jurisdictions", type="amount_share",
             num="HR", den="OUT", X=t["R03"][0], p=t["R03"][1],
             text=f"Wires to high-risk jurisdictions in a calendar month total more than {m(t['R03'][0])} "
                  f"and exceed {pc(t['R03'][1])} of all outgoing payments that month."),
        dict(id="R04", name="Significant change in high-risk activity", type="amount_growth",
             grp="HR", X=t["R04"][0], g=t["R04"][1], lookback=3,
             text=f"Wires to high-risk jurisdictions in a calendar month total more than {m(t['R04'][0])} "
                  f"and exceed the average of the previous 3 months by more than {pc(t['R04'][1])}."),
        dict(id="R05", name="Rapid movement of funds (in and out)", type="flow_through",
             src="IN", dst="OUT", x_on="dst", X=t["R05"][0], p=t["R05"][1],
             text=f"Outgoing payments in a calendar month total more than {m(t['R05'][0])} and amount "
                  f"to at least {pc(t['R05'][1])} of the funds received that month."),
        dict(id="R06", name="High-value / high-frequency international wires", type="amount_count",
             grp="INTL", X=t["R06"][0], k=t["R06"][1],
             text=f"International wires in a calendar month total more than {m(t['R06'][0])} "
                  f"across {t['R06'][1]} or more wires."),
        dict(id="R07", name="Cash deposit activity", type="amount_count",
             grp="CASH", X=t["R07"][0], k=t["R07"][1],
             text=f"Cash deposits in a calendar month total more than {m(t['R07'][0])} "
                  f"across {t['R07'][1]} or more deposits."),
        dict(id="R08", name="Profile deviation in total outflows", type="amount_growth",
             grp="OUT", X=t["R08"][0], g=t["R08"][1], lookback=3,
             text=f"Outgoing payments in a calendar month total more than {m(t['R08'][0])} and exceed "
                  f"the average of the previous 3 months by more than {pc(t['R08'][1])}."),
        dict(id="R09", name="Cash in, international wire out", type="flow_through",
             src="CASH", dst="INTL", x_on="src", X=t["R09"][0], p=t["R09"][1],
             text=f"Cash deposits in a calendar month total more than {m(t['R09'][0])} and international "
                  f"wires that month amount to at least {pc(t['R09'][1])} of them."),
        dict(id="R10", name="Funnel account (many inbound credits)", type="amount_count",
             grp="ELEC", X=t["R10"][0], k=t["R10"][1],
             text=f"Incoming electronic credits in a calendar month total more than {m(t['R10'][0])} "
                  f"across {t['R10'][1]} or more credits."),
        dict(id="R11", name="Large single international wire", type="single_txn",
             grp="FW", X=t["R11"],
             text=f"Any outgoing wire to a foreign, not high-risk, jurisdiction above {m(t['R11'])}."),
        # ---- daily and rolling-window rules ----
        dict(id="R12", name="Structuring: cash deposits just under the CTR threshold (rolling 7 days)",
             type="amount_count", grp="CASHB", X=0, k=t["R12"], window=7,
             text=f"{t['R12']} or more cash deposits of {m(BAND_LOW)} up to but not including "
                  f"{m(CTR_LIMIT)} within 7 days."),
        dict(id="R13", name="Cash velocity (rolling 7 days)", type="amount_count",
             grp="CASH", X=t["R13"][0], k=t["R13"][1], window=7,
             text=f"Cash deposits over 7 days total more than {m(t['R13'][0])} across "
                  f"{t['R13'][1]} or more deposits."),
        dict(id="R14", name="High-risk wire velocity (rolling 7 days)", type="amount_count",
             grp="HR", X=t["R14"][0], k=t["R14"][1], window=7,
             text=f"Wires to high-risk jurisdictions over 7 days total more than {m(t['R14'][0])} "
                  f"across {t['R14'][1]} or more wires."),
        dict(id="R15", name="Rapid movement of funds (rolling 7 days)", type="flow_through",
             src="IN", dst="OUT", x_on="dst", X=t["R15"][0], p=t["R15"][1], window=7,
             text=f"Outgoing payments over 7 days total more than {m(t['R15'][0])} and amount to at "
                  f"least {pc(t['R15'][1])} of the funds received over the same 7 days."),
        dict(id="R16", name="High-risk geography activity (rolling 30 days)", type="amount_count",
             grp="HR", X=t["R16"][0], k=t["R16"][1], window=30,
             text=f"Wires to high-risk jurisdictions over 30 days total more than {m(t['R16'][0])} "
                  f"across {t['R16'][1]} or more wires."),
        dict(id="R17", name="Daily outbound spike", type="amount_count",
             grp="OUT", X=t["R17"][0], k=t["R17"][1], window=1,
             text=f"Outgoing payments in one day total more than {m(t['R17'][0])} across "
                  f"{t['R17'][1]} or more payments."),
        # ---- standard-deviation rule ----
        dict(id="R18", name="Statistical outlier in high-risk activity", type="amount_zscore",
             grp="HR", X=t["R18"][0], z=t["R18"][1], lookback=3, baseline="rolling",
             text=f"Wires to high-risk jurisdictions in a calendar month total more than "
                  f"{m(t['R18'][0])} and exceed the average of the previous 3 months by more than "
                  f"{t['R18'][1]:g} standard deviations of those months."),
        # ---- inbound rules ----
        dict(id="R19", name="Large single wire from high-risk jurisdiction", type="single_txn",
             grp="HRIN", X=t["R19"],
             text=f"Any incoming wire from a high-risk jurisdiction above {m(t['R19'])}."),
        dict(id="R20", name="Inbound high-risk geography activity", type="amount_count",
             grp="HRIN", X=t["R20"][0], k=t["R20"][1],
             text=f"Wires from high-risk jurisdictions in a calendar month total more than "
                  f"{m(t['R20'][0])} across {t['R20'][1]} or more wires."),
        dict(id="R21", name="Significant change in incoming funds", type="amount_growth",
             grp="IN", X=t["R21"][0], g=t["R21"][1], lookback=3,
             text=f"Funds received in a calendar month total more than {m(t['R21'][0])} and exceed "
                  f"the average of the previous 3 months by more than {pc(t['R21'][1])}."),
        dict(id="R22", name="Inbound high-risk wire velocity (rolling 7 days)", type="amount_count",
             grp="HRIN", X=t["R22"][0], k=t["R22"][1], window=7,
             text=f"Wires from high-risk jurisdictions over 7 days total more than {m(t['R22'][0])} "
                  f"across {t['R22'][1]} or more wires."),
        dict(id="R23", name="Concentration of inflows from high-risk jurisdictions", type="amount_share",
             num="HRIN", den="IN", X=t["R23"][0], p=t["R23"][1],
             text=f"Wires from high-risk jurisdictions in a calendar month total more than "
                  f"{m(t['R23'][0])} and exceed {pc(t['R23'][1])} of all funds received that month."),
    ]


SEGMENTS = {
    "Retail": dict(
        thresholds={
            "R01": 10_000, "R02": (15_000, 3), "R03": (5_000, 0.25), "R04": (10_000, 1.0),
            "R05": (20_000, 0.90), "R06": (25_000, 5), "R07": (10_000, 3), "R08": (20_000, 2.0),
            "R09": (5_000, 0.50), "R10": (20_000, 15), "R11": 50_000,
            "R12": 3, "R13": (7_500, 2), "R14": (8_000, 2), "R15": (10_000, 0.80),
            "R16": (15_000, 3), "R17": (5_000, 2), "R18": (5_000, 3),
            "R19": 10_000, "R20": (10_000, 2), "R21": (15_000, 1.5), "R22": (5_000, 2), "R23": (5_000, 0.25),
        },
        # Envelope: what a plausible customer of this segment can do (assumptions, not rules).
        envelope=dict(in_cap=30_000, cash_cap=15_000, count_cap=150, ctr_avoid=True, opening_balance=0),
        # Last 3 months before the horizon (oldest first): the baseline for growth rules.
        history={"HR": [0, 0, 0], "FW": [0, 0, 0], "DOM": [3_000, 3_200, 2_900],
                 "CASH": [500, 400, 600], "ELEC": [3_500, 3_400, 3_600], "HRIN": [0, 0, 0]},
    ),
    "Small business": dict(
        thresholds={
            "R01": 50_000, "R02": (100_000, 5), "R03": (25_000, 0.30), "R04": (50_000, 1.0),
            "R05": (150_000, 0.90), "R06": (200_000, 10), "R07": (50_000, 10), "R08": (150_000, 2.0),
            "R09": (25_000, 0.50), "R10": (200_000, 40), "R11": 250_000,
            "R12": 3, "R13": (30_000, 5), "R14": (40_000, 2), "R15": (75_000, 0.80),
            "R16": (100_000, 5), "R17": (40_000, 4), "R18": (25_000, 3),
            "R19": 50_000, "R20": (50_000, 4), "R21": (150_000, 1.5), "R22": (25_000, 2), "R23": (25_000, 0.30),
        },
        envelope=dict(in_cap=300_000, cash_cap=100_000, count_cap=600, ctr_avoid=True, opening_balance=0),
        history={"HR": [0, 0, 0], "FW": [20_000, 18_000, 22_000], "DOM": [110_000, 120_000, 115_000],
                 "CASH": [30_000, 28_000, 32_000], "ELEC": [100_000, 110_000, 105_000], "HRIN": [0, 0, 0]},
    ),
    "High net worth": dict(
        thresholds={
            "R01": 100_000, "R02": (250_000, 5), "R03": (50_000, 0.30), "R04": (100_000, 1.0),
            "R05": (500_000, 0.90), "R06": (500_000, 10), "R07": (50_000, 5), "R08": (600_000, 2.0),
            "R09": (25_000, 0.50), "R10": (500_000, 30), "R11": 500_000,
            "R12": 3, "R13": (20_000, 2), "R14": (80_000, 2), "R15": (250_000, 0.80),
            "R16": (250_000, 5), "R17": (150_000, 3), "R18": (50_000, 3),
            "R19": 100_000, "R20": (200_000, 4), "R21": (750_000, 1.5), "R22": (100_000, 2), "R23": (100_000, 0.30),
        },
        envelope=dict(in_cap=1_500_000, cash_cap=50_000, count_cap=200, ctr_avoid=True, opening_balance=0),
        history={"HR": [10_000, 0, 15_000], "FW": [100_000, 80_000, 120_000], "DOM": [150_000, 160_000, 140_000],
                 "CASH": [0, 0, 0], "ELEC": [270_000, 250_000, 260_000], "HRIN": [20_000, 0, 30_000]},
    ),
}

HORIZON = 12  # months
CTR_LIMIT = 10_000  # with ctr_avoid, cash deposited in one day stays strictly below this
                    # (a currency transaction report aggregates a business day's cash)


def library(segment, schedule="daily", baseline=None):
    """baseline: override the standard-deviation rules' baseline ("rolling" or "fixed")."""
    rules = _rules(SEGMENTS[segment]["thresholds"])
    for r in rules:
        r.setdefault("window", "month")
        if baseline and r["type"] == "amount_zscore":
            r["baseline"] = baseline
        if r["window"] != "month":
            # a multi-day rule missing from a schedule would silently keep running daily
            assert schedule == "daily" or r["window"] == 1 or r["id"] in SCHEDULES[schedule], \
                f"{r['id']} is missing from the {schedule} schedule"
            r["runs"] = SCHEDULES[schedule].get(r["id"], "daily")
    return rules


def history(segment):
    """Monthly history for the 3 months before the horizon, keyed by channel. Cash history is all
    below the band. Days before the horizon are taken as the last history month spread evenly
    over 30 days, with no transaction counts."""
    h = dict(SEGMENTS[segment]["history"])
    h["CASHL"] = h.pop("CASH")
    h["CASHB"] = [0, 0, 0]
    return h


def daily_history(hist, channel):
    return hist[channel][-1] // 30  # whole dollars per day


# ---- calendar dates and run schedules ----
import datetime as _dt

YEAR = 2027  # any non-leap year that starts on the weekday wanted; used for weekdays and dates
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def date_of(day):
    return _dt.date(YEAR, 1, 1) + _dt.timedelta(days=day)


def runs_on(runs, day):
    if runs == "daily":
        return True
    kind, when = runs
    d = date_of(day)
    if kind == "weekly":
        return WEEKDAYS[d.weekday()] == when
    if kind == "monthly":
        return d.day == when if when != "last" else (d + _dt.timedelta(days=1)).day == 1
    raise ValueError(runs)


def run_days(r):
    """Days on which a rolling rule's window ends. Includes runs after the horizon whose
    window still holds a day of this year (no activity is assumed after the horizon)."""
    W = r["window"]
    return [e for e in range(DAYS + W - 1) if runs_on(r.get("runs", "daily"), e)]


def unmonitored(r):
    """Days of the year that no evaluation of a rolling rule looks at."""
    if r["window"] == "month" or r["type"] == "single_txn":
        return []
    seen = set()
    for e in run_days(r):
        seen.update(range(max(0, e - r["window"] + 1), min(e, DAYS - 1) + 1))
    return [d for d in range(DAYS) if d not in seen]


def runs_label(runs):
    if runs == "daily":
        return "daily"
    kind, when = runs
    if kind == "weekly":
        return f"weekly, {when}"
    return "monthly, last day" if when == "last" else f"monthly, day {when}"


# Rolling-rule schedules to compare. Unlisted rolling rules run daily.
SCHEDULES = {
    "daily": {},
    # a weekly batch: 7-day rules become back-to-back weeks, the 30-day rule runs once a week
    "weekly": {"R12": ("weekly", "Sun"), "R13": ("weekly", "Sun"), "R14": ("weekly", "Sun"),
               "R15": ("weekly", "Sun"), "R16": ("weekly", "Sun"), "R22": ("weekly", "Sun")},
    # a month-end batch: the same lookbacks, evaluated only on the last day of each month
    "month-end": {"R12": ("monthly", "last"), "R13": ("monthly", "last"), "R14": ("monthly", "last"),
                  "R15": ("monthly", "last"), "R16": ("monthly", "last"), "R22": ("monthly", "last")},
}


# ---- the model's own reading of a rule (for the sign-off table) ----
def _grp(g):
    return {"CASHB": f"cash deposits in [{BAND_LOW:,}, {CTR_LIMIT:,})"}.get(g, g)


def reading(r):
    """The rule as the model encodes it: alert iff every condition holds."""
    ty = r["type"]
    if r["window"] == "month":
        per = "calendar month"
    else:
        per = "1 day" if r["window"] == 1 else f"{r['window']} days ending on each run day"
    if ty == "single_txn":
        return f"some transaction t in {r['grp']} with amount(t) > {r['X']:,}"
    if ty == "amount_count":
        a = f"sum({_grp(r['grp'])}) > {r['X']:,} AND " if r["X"] > 0 else ""
        return f"{a}count({_grp(r['grp'])}) >= {r['k']}, over the {per}"
    if ty == "amount_share":
        return (f"sum({r['num']}) > {r['X']:,} AND sum({r['num']}) > {r['p']:.0%} x sum({r['den']}), "
                f"over the {per}")
    if ty == "amount_growth":
        return (f"sum({r['grp']}) > {r['X']:,} AND sum({r['grp']}) > {1 + r['g']:.2f} x mean of the "
                f"previous {r['lookback']} calendar months")
    if ty == "amount_zscore":
        base = (f"the previous {r['lookback']} calendar months" if r["baseline"] == "rolling" else
                f"the {r['lookback']} calendar months before the year (fixed profile)")
        return (f"sum({r['grp']}) > {r['X']:,} AND sum({r['grp']}) > mean + {r['z']:g} x sample sd of "
                f"{base}")
    if ty == "flow_through":
        return (f"sum({r[r['x_on']]}) > {r['X']:,} AND sum({r['dst']}) >= {r['p']:.0%} x sum({r['src']}), "
                f"over the {per}")
    raise ValueError(ty)


# Points a person must confirm because the source wording leaves them open.
ASSUMPTIONS = {
    "single_txn": "Compares each transaction, not the day's total.",
    "amount_count": "Counts transactions, not counterparties; 'more than' is strict, 'or more' is not.",
    "amount_share": "A month with no outgoing payments has share 0, so it cannot alert.",
    "amount_growth": "Previous months come from the customer's history before the year starts.",
    "amount_zscore": "Sample standard deviation (divide by n-1); 'previous 3 months' is recomputed every "
                     "month (rolling), not a profile fixed in advance; sd 0 means any amount above X "
                     "and the mean alerts.",
    "flow_through": "Funds received and sent in the same window, in any order; no matching of dollars.",
}


# ---- questions the optimiser can answer ----
OBJECTIVES = {
    "HR": "sent to high-risk jurisdictions",
    "HRIN": "received from high-risk jurisdictions",
    "OUT": "sent out in total",
    "IN": "received in total",
    "CASH": "deposited in cash",
    "THRU": "passed through the account (the smaller of total in and total out)",
}
