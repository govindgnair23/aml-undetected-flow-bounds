# To do

## Richer aggregates
- [ ] Define zero-denominator behaviour explicitly for every ratio rule (e.g. no outflows means share = 0).
- [ ] Standard-deviation rules ("current > mean + k × std dev of prior N periods"):
  - [ ] history fixed (before the horizon or an assumed profile): encode as a plain threshold;
  - [ ] history controlled by the adversary: non-linear. Bound it with a relaxation and a witness, using a
        non-linear solver or a piecewise approximation. Quantify the "noisy history" evasion, where
        alternating big and small periods inflate the std dev and raise the threshold.
- [ ] Distinct counts (counterparties, countries) and largest-transaction aggregates.

## Lookbacks and run dates
- [ ] Add a run schedule per rule (daily, weekly on a given weekday, monthly on a given date), so windows
      are checked only on run dates.
- [ ] Report gaps caused by timing: lookback shorter than the run interval (unmonitored days), and bursts
      split across fixed run-date boundaries.
- [ ] Plan for scale: split large libraries (100+ rules) by channel or rule group.

## Questions the optimiser can answer
- [ ] Make the objective configurable:
  - [ ] maximum outflow (all, or to given destinations): today's setup;
  - [ ] maximum inflow (e.g. cash, or wires from high-risk jurisdictions);
  - [ ] maximum flow-through (the smaller of total in and total out);
  - [ ] maximum pass-through within N days (money held at most N days).

## User input
- [ ] Import rule definitions exported from the monitoring system's configuration rather than retyping
      them: conditions, thresholds per segment, lookback, run schedule, and which transactions count.
- [ ] Reference lists: high-risk countries, transaction-code to channel mapping.
- [ ] Per-segment envelope (inflow, transaction counts, starting balance), and history or baseline for
      profile rules.
- [ ] The question: objective and horizon.

## Setup safeguards (agent-assisted configuration)
- [ ] Generate a rule-by-rule table, each rule as written next to how it is encoded, for a person to sign off.
- [ ] Flag ambiguous rule semantics instead of guessing: more-than versus at-least, calendar month versus
      30 days, reversals, time zones.
- [ ] Replay real historical transactions through both the production monitoring system and `engine.py`,
      and require their alerts to match before the numbers are relied on.
- [ ] Keep the existing checks: both bounds must meet, monotonicity checks, and independent replay of every
      witness.

## Proofs
- [ ] Independent upper-bound checker in exact rational arithmetic: the solver emits a certificate, and a
      small checker verifies it without the solver.
- [ ] Lean: prove once that the relaxations are valid, check certificates against a Lean specification of
      the rules, and start with the toy structuring library.
