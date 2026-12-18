# aml_bound: worst-case undetected flow under an AML rule library

Prototype for the question: *over 12 months, how much can one customer in a segment send to
high-risk jurisdictions without any rule alerting?*

| File | Role |
|---|---|
| `library.py` | Rule library (11 rules, as data), segment thresholds, envelopes, history |
| `model.py` | MILP encoding: maximise flow to high-risk jurisdictions with every rule kept false |
| `engine.py` | Independent rule engine that replays the witness transaction by transaction |
| `run.py` | Runs all segments plus the sensitivity analyses and writes `report.md` |

```bash
pip install -r requirements.txt
```

```bash
python3 run.py
```

## Rules and envelope

A rule alerts when **all** its conditions hold, so it is evaded by keeping **any one** false.
The **envelope** is a set of assumptions about what a plausible customer in the segment can do:
monthly inflow, cash, transaction counts, and avoiding currency transaction reports. Without it,
padding with clean flow can make many libraries unbounded. The report gives B both with and
without the envelope.

Rule types: `single_txn`, `amount_count`, `amount_share`, `amount_growth`, `flow_through`.
To add a rule, add a dict in `library.py`. Both `model.py` and `engine.py` support every type.
A new *type* needs an encoding in `model.py` and an evaluator in `engine.py`. Keeping those two
implementations separate is deliberate: the engine is the check on the encoding.

## Limits

Monthly granularity only, so no rolling daily or weekly windows yet. Single customer only. The
thresholds are illustrative, not any vendor's defaults.
