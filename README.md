# aml-undetected-flow-bounds

Worst-case undetected flow under an AML rule library, as a prototype for the question: *over
12 months, how much can one customer in a segment send to high-risk jurisdictions without any
rule alerting?*

See [`report.md`](report.md) for the results. Each witness plan, as dated transactions, is in
[`witness/`](witness).

| File | Role |
|---|---|
| `library.py` | Rule library (17 rules, as data), segment thresholds, envelopes, history, calendar |
| `model.py` | MILP models that bracket B: a relaxation for the upper bound, a restriction for the witness |
| `engine.py` | Independent rule engine that replays a witness transaction by transaction |
| `run.py` | Runs all segments and the sensitivity analyses, and writes `report.md` and `witness/` |
| `lean/` | Lean pilot: machine-checked soundness and tightness for a toy library (see `lean/README.md`) |

```bash
pip install -r requirements.txt
```

```bash
python3 run.py
```

A full run takes about an hour on 4 cores.

## Rules, windows and the envelope

A rule alerts when **all** its conditions hold, so it is evaded by keeping **any one** false.
Rules run over a calendar month, a single day, or a rolling window of W days that is checked
on every day of the year.

| Type | Alerts when |
|---|---|
| `single_txn` | any single transaction in the group is above X |
| `amount_count` | total > X and count ≥ k (X = 0 means any amount) |
| `amount_share` | total > X and share of another group > p |
| `amount_growth` | total > X and total > (1+g) × mean of the prior months (monthly only) |
| `flow_through` | total > X and outflow ≥ p × inflow |

Cash deposits between $8,000 and $10,000 form their own group (`CASHB`), which the
structuring rule counts. The engine classifies each deposit by its amount.

The **envelope** is a set of assumptions about what a plausible customer in the segment can do:
monthly inflow, cash, transaction counts, and keeping each day's cash below the currency
transaction report threshold. Without it, padding with clean flow can make many libraries
unbounded, so the report gives B both with and without it.

## How B is computed

The exact problem, a 365-day grid with every rolling window checked on every day, is too hard
to solve directly. Both HiGHS and CP-SAT were tried, and neither found good plans or useful
bounds in minutes. So B is bracketed instead:

- **Upper bound, from a relaxation.** The same rules on 12 monthly periods or about 63
  week-and-month blocks. Rolling rules are checked only on windows made of whole periods, and
  amounts are real numbers. Removing constraints can only raise the optimum, so it is a proven
  upper bound.
- **Lower bound, from a restriction.** Transactions are allowed only on evenly spaced slot
  days, every real window is still checked, and amounts stay $1 clear of each threshold. The
  plan is replayed through `engine.py`, and a plan that raises any alert is discarded.

When the two meet, B is known. This split also suits the Lean plan: the relaxation is the
soundness side, and the witness is the tightness side.

To add a rule, add a dict in `library.py`. A new rule *type* needs an encoding in `model.py`
and an evaluator in `engine.py`. Keeping those two implementations separate is deliberate:
the engine is the check on the encoding.

## Limits

Single customer only. The thresholds are illustrative, not any vendor's defaults. The
calendar is one non-leap year.
