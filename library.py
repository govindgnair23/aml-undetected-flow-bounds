"""Rule library and customer-segment envelopes.

Every rule is data: a type, a window and thresholds. Two independent consumers read it:
  model.py  - encodes each rule as MILP constraints (what the adversary must keep false)
  engine.py - evaluates each rule on a concrete list of transactions (the "production engine" stand-in)

Thresholds are illustrative, not any vendor's defaults. The rule types follow
scenarios that recur in public practitioner and regulator material: large
wires to high-risk jurisdictions, high-risk geography activity, significant
change, rapid movement of funds, cash structuring, funnel accounts.

Time is a grid of days over one calendar year (365 days). A rule's `window` is either
"month" (evaluated once per calendar month) or an integer W (evaluated every day over the
rolling W days ending that day; W=1 is a daily rule).

Channels (per day, per customer):
  HR     outbound wires to high-risk jurisdictions
  FW     outbound wires to other foreign jurisdictions
  DOM    domestic outbound payments
  CASHB  cash deposits inside the structuring band [BAND_LOW, CTR_LIMIT)
  CASHL  cash deposits below BAND_LOW
  ELEC   inbound electronic credits (ACH, wire, P2P)
The cash split exists only so the MILP can count deposits in the band; the engine sees one
CASH channel and classifies each deposit by its amount.
Derived groups:
  OUT = HR + FW + DOM    INTL = HR + FW    CASH = CASHB + CASHL    IN = CASH + ELEC
"""

GROUPS = {
    "HR": ["HR"], "FW": ["FW"], "DOM": ["DOM"], "ELEC": ["ELEC"],
    "CASHB": ["CASHB"], "CASHL": ["CASHL"], "CASH": ["CASHB", "CASHL"],
    "OUT": ["HR", "FW", "DOM"],
    "INTL": ["HR", "FW"],
    "IN": ["CASHB", "CASHL", "ELEC"],
}
OUT_CH = ["HR", "FW", "DOM"]
IN_CH = ["CASHB", "CASHL", "ELEC"]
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
#   flow_through  : sum(x_on) > X AND  sum(dst) >= p * sum(src)      (x_on is "src" or "dst")
# Window: "month" unless the rule sets `window` to a number of days (rolling). amount_growth is
# monthly only. single_txn looks at each transaction, so its window does not matter.
# Counts over a group are counts of transactions; "CASHB" counts cash deposits in the band.

def _rules(t):
    """t: dict of per-segment thresholds keyed by rule id."""
    return [
        dict(id="R01", name="Large single wire to high-risk jurisdiction", type="single_txn",
             grp="HR", X=t["R01"]),
        dict(id="R02", name="High-risk geography activity", type="amount_count",
             grp="HR", X=t["R02"][0], k=t["R02"][1]),
        dict(id="R03", name="Concentration of outflows to high-risk jurisdictions", type="amount_share",
             num="HR", den="OUT", X=t["R03"][0], p=t["R03"][1]),
        dict(id="R04", name="Significant change in high-risk activity", type="amount_growth",
             grp="HR", X=t["R04"][0], g=t["R04"][1], lookback=3),
        dict(id="R05", name="Rapid movement of funds (in and out)", type="flow_through",
             src="IN", dst="OUT", x_on="dst", X=t["R05"][0], p=t["R05"][1]),
        dict(id="R06", name="High-value / high-frequency international wires", type="amount_count",
             grp="INTL", X=t["R06"][0], k=t["R06"][1]),
        dict(id="R07", name="Cash deposit activity", type="amount_count",
             grp="CASH", X=t["R07"][0], k=t["R07"][1]),
        dict(id="R08", name="Profile deviation in total outflows", type="amount_growth",
             grp="OUT", X=t["R08"][0], g=t["R08"][1], lookback=3),
        dict(id="R09", name="Cash in, international wire out", type="flow_through",
             src="CASH", dst="INTL", x_on="src", X=t["R09"][0], p=t["R09"][1]),
        dict(id="R10", name="Funnel account (many inbound credits)", type="amount_count",
             grp="ELEC", X=t["R10"][0], k=t["R10"][1]),
        dict(id="R11", name="Large single international wire", type="single_txn",
             grp="FW", X=t["R11"]),
        # ---- daily and rolling-window rules ----
        dict(id="R12", name="Structuring: cash deposits just under the CTR threshold (rolling 7 days)",
             type="amount_count", grp="CASHB", X=0, k=t["R12"], window=7),
        dict(id="R13", name="Cash velocity (rolling 7 days)", type="amount_count",
             grp="CASH", X=t["R13"][0], k=t["R13"][1], window=7),
        dict(id="R14", name="High-risk wire velocity (rolling 7 days)", type="amount_count",
             grp="HR", X=t["R14"][0], k=t["R14"][1], window=7),
        dict(id="R15", name="Rapid movement of funds (rolling 7 days)", type="flow_through",
             src="IN", dst="OUT", x_on="dst", X=t["R15"][0], p=t["R15"][1], window=7),
        dict(id="R16", name="High-risk geography activity (rolling 30 days)", type="amount_count",
             grp="HR", X=t["R16"][0], k=t["R16"][1], window=30),
        dict(id="R17", name="Daily outbound spike", type="amount_count",
             grp="OUT", X=t["R17"][0], k=t["R17"][1], window=1),
    ]


SEGMENTS = {
    "Retail": dict(
        thresholds={
            "R01": 10_000, "R02": (15_000, 3), "R03": (5_000, 0.25), "R04": (10_000, 1.0),
            "R05": (20_000, 0.90), "R06": (25_000, 5), "R07": (10_000, 3), "R08": (20_000, 2.0),
            "R09": (5_000, 0.50), "R10": (20_000, 15), "R11": 50_000,
            "R12": 3, "R13": (7_500, 2), "R14": (8_000, 2), "R15": (10_000, 0.80),
            "R16": (15_000, 3), "R17": (5_000, 2),
        },
        # Envelope: what a plausible customer of this segment can do (assumptions, not rules).
        envelope=dict(in_cap=30_000, cash_cap=15_000, count_cap=150, ctr_avoid=True, opening_balance=0),
        # Last 3 months before the horizon (oldest first): the baseline for growth rules.
        history={"HR": [0, 0, 0], "FW": [0, 0, 0], "DOM": [3_000, 3_200, 2_900],
                 "CASH": [500, 400, 600], "ELEC": [3_500, 3_400, 3_600]},
    ),
    "Small business": dict(
        thresholds={
            "R01": 50_000, "R02": (100_000, 5), "R03": (25_000, 0.30), "R04": (50_000, 1.0),
            "R05": (150_000, 0.90), "R06": (200_000, 10), "R07": (50_000, 10), "R08": (150_000, 2.0),
            "R09": (25_000, 0.50), "R10": (200_000, 40), "R11": 250_000,
            "R12": 3, "R13": (30_000, 5), "R14": (40_000, 2), "R15": (75_000, 0.80),
            "R16": (100_000, 5), "R17": (40_000, 4),
        },
        envelope=dict(in_cap=300_000, cash_cap=100_000, count_cap=600, ctr_avoid=True, opening_balance=0),
        history={"HR": [0, 0, 0], "FW": [20_000, 18_000, 22_000], "DOM": [110_000, 120_000, 115_000],
                 "CASH": [30_000, 28_000, 32_000], "ELEC": [100_000, 110_000, 105_000]},
    ),
    "High net worth": dict(
        thresholds={
            "R01": 100_000, "R02": (250_000, 5), "R03": (50_000, 0.30), "R04": (100_000, 1.0),
            "R05": (500_000, 0.90), "R06": (500_000, 10), "R07": (50_000, 5), "R08": (600_000, 2.0),
            "R09": (25_000, 0.50), "R10": (500_000, 30), "R11": 500_000,
            "R12": 3, "R13": (20_000, 2), "R14": (80_000, 2), "R15": (250_000, 0.80),
            "R16": (250_000, 5), "R17": (150_000, 3),
        },
        envelope=dict(in_cap=1_500_000, cash_cap=50_000, count_cap=200, ctr_avoid=True, opening_balance=0),
        history={"HR": [10_000, 0, 15_000], "FW": [100_000, 80_000, 120_000], "DOM": [150_000, 160_000, 140_000],
                 "CASH": [0, 0, 0], "ELEC": [270_000, 250_000, 260_000]},
    ),
}

HORIZON = 12  # months
CTR_LIMIT = 10_000  # with ctr_avoid, cash deposited in one day stays strictly below this
                    # (a currency transaction report aggregates a business day's cash)


def library(segment):
    rules = _rules(SEGMENTS[segment]["thresholds"])
    for r in rules:
        r.setdefault("window", "month")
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
