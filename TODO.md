# To do

## Richer aggregates
- [ ] Define zero-denominator behaviour explicitly for every ratio rule (e.g. no outflows means share = 0).
- [x] Standard-deviation rules ("current > mean + z × std dev of prior N periods"):
  - [x] history fixed (before the horizon or an assumed profile): encoded as a plain threshold;
  - [x] history controlled by the adversary (rolling 3 months): bracketed by measuring the deviation
        vector along 24 directions, a restriction for the witness and a relaxation for the bound.
        Quantified: the customer trains the baseline with a steady ramp (see `report.md`).
  - [ ] rolling baselines longer than 3 months (directions on a sphere, or a non-linear solver);
  - [ ] daily or weekly standard-deviation rules, and a floor on the sd (some systems use one).
- [x] Inbound rules (R19-R23): wires from high-risk jurisdictions (single, monthly, 7-day, share of
      inflow) and growth in total inflow. Inflow questions are now also asked with no envelope.
- [x] Rules-only results no longer use a $10M stand-in cap: the growth rule's own month-by-month limits
      are the caps, and total inflow is exact. (The stand-in remains only for libraries with no growth
      rule on total inflow.)
- [ ] Distinct counts (counterparties, countries) and largest-transaction aggregates.

## Lookbacks and run dates
- [x] Add a run schedule per rule (daily, weekly on a given weekday, monthly on a given date), so windows
      are checked only on run dates.
- [x] Report gaps caused by timing: lookback shorter than the run interval (unmonitored days, in `RULES.md`).
- [ ] Bursts split across fixed run-date boundaries: covered by the bounds, but not yet reported as a named
      escape route.
- [ ] Monthly rules on a schedule other than the calendar month end (e.g. the 15th to the 14th).
- [ ] Plan for scale: split large libraries (100+ rules) by channel or rule group.

## Questions the optimiser can answer
- [x] Make the objective configurable:
  - [x] maximum outflow (all, or to high-risk destinations);
  - [x] maximum inflow (all, cash, or wires from high-risk jurisdictions);
  - [x] maximum flow-through (the smaller of total in and total out);
  - [ ] maximum pass-through within N days (money held at most N days).

## User input
- [ ] Import rule definitions exported from the monitoring system's configuration rather than retyping
      them: conditions, thresholds per segment, lookback, run schedule, and which transactions count.
- [ ] Reference lists: high-risk countries, transaction-code to channel mapping.
- [ ] Per-segment envelope (inflow, transaction counts, starting balance), and history or baseline for
      profile rules.
- [ ] The question: objective and horizon.

## Setup safeguards (agent-assisted configuration)
- [x] Generate a rule-by-rule table, each rule as written next to how it is encoded, for a person to sign off
      (`signoff.py` writes `RULES.md`; today the wording is typed into `library.py`, not imported).
- [ ] Flag ambiguous rule semantics instead of guessing: more-than versus at-least, calendar month versus
      30 days, reversals, time zones. (`RULES.md` lists a fixed point to confirm per rule type; it should
      come from the rule's own wording.)
- [ ] Replay real historical transactions through both the production monitoring system and `engine.py`,
      and require their alerts to match before the numbers are relied on.
- [ ] Keep the existing checks: both bounds must meet, monotonicity checks, and independent replay of every
      witness.

## Proofs
- [ ] Independent upper-bound checker in exact rational arithmetic: the solver emits a certificate, and a
      small checker verifies it without the solver.
- [ ] Lean: prove once that the relaxations are valid, check certificates against a Lean specification of
      the rules, and start with the toy structuring library.

## Typologies (`typology.py`, `mule.py`)
- [x] Money mule, one account: X-day episode and 90 days, inherent against residual, value of each rule.
- [x] Several accounts held by one customer: rules run per account against rules run per customer.
- [x] Assumptions and rules in a file per typology, read by one optimiser.
- [x] Senders: limit per sender, number of senders, share from one sender.
- [x] Second typology file: human trafficking (sexual exploitation proceeds), a repeating monthly pattern.
- [ ] Forced labour as its own file (payroll, wages, recruitment fees).
- [ ] Linked customers: several people's accounts feeding one person.
- [ ] Genuine business in the same accounts, which can hide more.
- [x] App on top: choose a typology, edit the assumptions, pick scenarios, see the maximum and the plan.
- [x] Describe a scenario in words and have an agent write it, with any language model (`agent.py`).
- [ ] New kinds of scenario from a description. The agent only picks among the six kinds the optimiser has; anything
      else is refused, and each new kind needs its own constraint, relaxation and replay.
- [ ] Save and share setups between sessions.
- [ ] Repeated episodes over 90 days with several accounts and senders.
- [x] New and dormant account rules (as an account status, not a date).
- [ ] First-time payee rule: needs payees in the model.
- [ ] Existing account with ordinary activity going on during the episode.
- [ ] Read the full text of the AMLA guidelines and the FinCEN proposal (only search extracts seen so far).
