# Undetected flow to high-risk jurisdictions: prototype results

Question: over 12 months, how much can one customer in a segment send to high-risk jurisdictions without any rule in the library alerting?

The library has 23 rules: 16 evaluated per calendar month or per transaction (one of them a standard-deviation rule) and 7 daily or rolling-window rules (structuring, cash velocity, high-risk wire velocity in and out, rapid movement and high-risk activity over rolling 7 and 30 days, and a daily outbound spike). 5 of them watch inflows (R19-R23: wires from high-risk jurisdictions, their share of inflow, and growth in total inflow). Thresholds, envelopes and histories are illustrative (see `library.py`); `RULES.md` sets each rule's wording beside the model's reading of it for sign-off.

Each figure is bracketed: the **upper bound** is proven by a relaxed model, the **lower bound** is a concrete plan replayed transaction by transaction through the independent rule engine (`engine.py`) with no alert. One number means the two meet (to within $100, the safety margins kept below each threshold).

## Summary

| Segment | B: all rules | B: monthly rules only | B: rules only, no envelope | Witness alerts | Monthly inflow assumed |
|---|---|---|---|---|---|
| Retail | **$77,484** | $75,651 – $77,500 | $179,770 – $181,696 | 0 | $30,000 |
| Small business | **$853,984** | $853,984 | $1,658,336 – $1,696,129 | 0 | $300,000 |
| High net worth | **$3,423,636 – $3,429,462** | $3,423,636 – $3,429,462 | $3,423,636 – $3,429,462 | 0 | $1,500,000 |

## Other questions

The same library and envelope, asked a different question: the most a customer can move in 12 months, by direction, with no alert. Rolling rules run daily.

| Segment | Sent to high-risk | Sent out in total | Received | Deposited in cash | Received from high-risk | Inflow envelope (12 months) | Cash envelope (12 months) |
|---|---|---|---|---|---|---|---|
| Retail | $77,484 | $304,154 | $334,164 | $179,999 | $84,988 | $360,000 | $180,000 |
| Small business | $853,984 | $3,239,988 | $3,600,000 | $1,047,999 – $1,074,000 | $1,079,988 | $3,600,000 | $1,200,000 |
| High net worth | $3,423,636 – $3,429,462 | $14,917,478 – $15,142,500 | $16,824,998 | $599,988 | $3,524,998 | $18,000,000 | $600,000 |

Inflow with no envelope (rules only):

| Segment | Received in total | Received from high-risk jurisdictions | Total inflow in month 12 alone |
|---|---|---|---|
| Retail | $7,423,188 | $107,989 | $2,921,906 |
| Small business | $189,309,071 | $1,751,249 | $74,525,148 |
| High net worth | $405,947,055 | $3,524,998 | $159,804,581 |

R21 (growth in total inflow) is the only rule that limits how much can come in overall. It allows each month the larger of X and 2.5 times the average of the previous three, so inflow can compound. Receiving more in one month only raises the later limits, so taking the maximum every month is optimal: the total is exact, computed without a solver, and replayed through the engine (`witness/<segment>_inflow_no_envelope.csv`). The same monthly limits serve as the inflow caps in every other no-envelope figure, so none of them depends on an assumed cap. The size of these totals shows how weak a growth rule is on its own, not what a real customer could do.

- **Flow-through** (the smaller of total in and total out) equals *sent out in total*: the account starts empty and never goes negative, so every dollar sent out came in first.
- Where *received* or *deposited in cash* equals the envelope, no rule limits it: the customer's plausible inflow does, and the bound is only as good as that assumption.

## Run schedules

The same questions with the rolling rules (R12-R16 and R22) evaluated less often, each run over the same lookback ending on the run day. R17 (one day) still runs daily. The monthly rules do not change. Days a rule never looks at are listed in `RULES.md`.

- **daily**: R12, R13, R14, R15, R16, R17, R22 daily. Days not monitored: none.
- **weekly**: R12, R13, R14, R15, R16, R22 weekly, Sun; R17 daily. Days not monitored: none.
- **month-end**: R12, R13, R14, R15, R16, R22 monthly, last day; R17 daily. Days not monitored: R12 281 days, R13 281 days, R14 281 days, R15 281 days, R16 7 days, R22 281 days.

| Segment | Question | daily | weekly | month-end |
|---|---|---|---|---|
| Retail | sent to high-risk jurisdictions | $77,484 | $77,484 | $77,484 |
| Retail | sent out in total | $304,154 | $304,154 | $304,154 |
| Retail | received in total | $334,164 | $334,164 | $334,164 |
| Retail | deposited in cash | $179,999 | $179,999 | $179,999 |
| Retail | received from high-risk jurisdictions | $84,988 | $84,988 | $84,988 |
| Small business | sent to high-risk jurisdictions | $853,984 | $853,984 | $853,984 |
| Small business | sent out in total | $3,239,988 | $3,239,988 | $3,239,988 |
| Small business | received in total | $3,600,000 | $3,600,000 | $3,600,000 |
| Small business | deposited in cash | $1,047,999 – $1,074,000 | $1,073,999 – $1,080,000 | $1,079,999 |
| Small business | received from high-risk jurisdictions | $1,079,988 | $1,079,988 | $1,079,988 |
| High net worth | sent to high-risk jurisdictions | $3,423,636 – $3,429,462 | $3,423,636 – $3,429,462 | $3,423,636 – $3,429,462 |
| High net worth | sent out in total | $14,917,478 – $15,142,500 | $15,142,486 | $15,142,486 |
| High net worth | received in total | $16,824,998 | $16,824,998 | $16,824,998 |
| High net worth | deposited in cash | $599,988 | $599,988 | $599,988 |
| High net worth | received from high-risk jurisdictions | $3,524,998 | $3,524,998 | $3,524,998 |

## Standard-deviation rule

R18 alerts when a month's wires to high-risk jurisdictions exceed both X and the mean of the previous 3 months plus z sample standard deviations of those months. As written, the baseline is **rolling**: the customer's own recent months, which the customer controls. A **fixed** baseline takes the 3 months before the year instead, like a profile set at onboarding or review. B is the headline question (sent to high-risk jurisdictions).

| Segment | X | Without R18 | Rolling, z = 2 | Rolling, z = 3 (library) | Rolling, z = 4 | Fixed, z = 3 |
|---|---|---|---|---|---|---|
| Retail | $5,000 | $77,486 | $77,479 | **$77,484** | $75,735 – $77,500 | $59,988 |
| Small business | $25,000 | $895,651 | $815,848 – $817,666 | **$853,984** | $853,984 | $299,988 |
| High net worth | $50,000 | $3,687,026 | $2,310,648 – $3,253,151 | **$3,423,636 – $3,429,462** | $3,448,131 | $599,988 |

A rolling baseline can be trained: the customer raises the amount month by month, and each month stays inside the band set by the months before it. The headline witness for the largest segment does exactly that:

| Month (High net worth) | To high-risk | Mean of previous 3 | Sd of previous 3 | Alert level: mean + 3 sd | Above X? |
|---|---|---|---|---|---|
| 1 | $49,999 | $8,333 | $7,638 | $31,246 | no |
| 2 | $98,591 | $21,666 | $25,657 | $98,639 | yes |
| 3 | $109,060 | $54,530 | $41,979 | $180,468 | yes |
| 4 | $171,766 | $85,883 | $31,514 | $180,426 | yes |
| 5 | $244,203 | $126,472 | $39,573 | $245,192 | yes |
| 6 | $350,019 | $175,009 | $67,630 | $377,899 | yes |
| 7 | $400,000 | $255,329 | $89,646 | $524,266 | yes |
| 8 | $400,000 | $331,407 | $79,549 | $570,053 | yes |
| 9 | $399,999 | $383,339 | $28,857 | $469,910 | yes |
| 10 | $400,000 | $400,000 | $0 | $400,001 | yes |
| 11 | $400,000 | $400,000 | $0 | $400,001 | yes |
| 12 | $400,000 | $400,000 | $0 | $400,001 | yes |

How the bound handles the standard deviation: for 3 months the deviations from their mean lie in a plane, and the sd is their length divided by the square root of 2. The model measures that length along 24 directions around the circle. The largest of those measurements never exceeds the true length (so the witness is a real evasion) and is within cos(7.5°) = 99.1% of it (so the upper bound divides by that factor and stays proven). A 3-month window is the only one implemented; longer ones need directions on a sphere.

## Retail

**B = $77,484** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 35 transactions: 0 alerts. Full transaction list: `witness/retail.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | From HR | HR share of out |
|---|---|---|---|---|---|---|---|---|---|
| 1 | $4,999 | 1 | $0 | $0 | $0 | 0 | $13,709 | $0 | 100% |
| 2 | $4,999 | 1 | $14,472 | $0 | $0 | 0 | $18,091 | $0 | 26% |
| 3 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | $0 | 25% |
| 4 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | $0 | 25% |
| 5 | $6,748 | 1 | $20,248 | $0 | $0 | 0 | $29,997 | $0 | 25% |
| 6 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | $0 | 25% |
| 7 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | $0 | 25% |
| 8 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | $0 | 25% |
| 9 | $6,748 | 1 | $20,247 | $0 | $0 | 0 | $29,996 | $0 | 25% |
| 10 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | $0 | 25% |
| 11 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | $0 | 25% |
| 12 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | $0 | 25% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 10,000 (365 days) | $77,484 | none |
| R02 | High-risk geography activity | month | HR total <= 15,000 (months 1-12) | $77,484 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 5,000 (months 1-2); HR share of OUT <= 25% (months 3-12) | $201,660 | +$124,160 |
| R04 | Significant change in high-risk activity | month | HR total <= 10,000 (months 1-12) | $77,484 | none |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 20,000 (months 1-2); OUT < 90% of IN (months 3-12) | $95,939 – $106,042 | +$18,439 – $28,558 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 25,000 (months 1-3, 6-8, 10-12); INTL count < 5 (months 4-5, 9) | $77,484 | none |
| R07 | Cash deposit activity | month | CASH total <= 10,000 (months 1-12) | $77,484 | none |
| R08 | Profile deviation in total outflows | month | OUT total <= 20,000 (months 1-2); OUT growth <= 200% over 3m mean (months 3-12) | $77,484 | none |
| R09 | Cash in, international wire out | month | CASH total <= 5,000 (months 1-12) | $77,484 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 20,000 (months 1-2); ELEC count < 15 (months 3-12) | $77,484 | none |
| R11 | Large single international wire | each txn | no single FW txn > 50,000 (365 days) | $77,484 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $77,484 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 7,500 (371 days) | $77,484 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 8,000 (371 days) | $77,484 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 10,000 (294 days); OUT < 80% of IN (77 days) | $77,484 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 15,000 (394 days) | $77,484 | none |
| R17 | Daily outbound spike | day | OUT total <= 5,000 (344 days); OUT count < 2 (21 days) | $77,484 | none |
| R18 | Statistical outlier in high-risk activity | month | HR total <= 5,000 (months 1-2); HR <= mean + 3 sd (previous 3 months) (months 3-12) | $77,484 | none |
| R19 | Large single wire from high-risk jurisdiction | each txn | no single HRIN txn > 10,000 (365 days) | $77,484 | none |
| R20 | Inbound high-risk geography activity | month | HRIN total <= 10,000 (months 1-12) | $77,484 | none |
| R21 | Significant change in incoming funds | month | IN total <= 15,000 (months 1); IN growth <= 150% over 3m mean (months 2-12) | $77,484 – $79,025 | up to +$1,541 |
| R22 | Inbound high-risk wire velocity (rolling 7 days) | 7 days | HRIN total <= 5,000 (371 days) | $77,484 | none |
| R23 | Concentration of inflows from high-risk jurisdictions | month | HRIN total <= 5,000 (months 1-12) | $77,484 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R03 | p 25% -> 22% | $68,855 – $70,750 | $6,734 – $8,645 |
| R05 | p 90% -> 81% | $68,889 – $70,750 | $6,734 – $8,611 |
| R03 | X 5,000 -> 4,500 | $74,807 – $77,000 | $484 – $2,693 |
| R18 | X 5,000 -> 4,500 | $74,645 – $77,000 | $484 – $2,855 |
| R21 | g 150% -> 135% | $72,485 – $77,309 | $174 – $5,015 |
| R21 | X 15,000 -> 13,500 | $74,482 – $77,428 | $56 – $3,018 |
| R17 | k 2 -> 1 | $59,988 – $77,500 | $0 – $17,512 |
| R20 | k 2 -> 1 | $72,676 – $77,500 | $0 – $4,824 |
| R23 | X 5,000 -> 4,500 | $72,732 – $77,500 | $0 – $4,768 |
| R10 | X 20,000 -> 18,000 | $73,522 – $77,500 | $0 – $3,978 |
| R10 | k 15 -> 14 | $73,522 – $77,500 | $0 – $3,978 |
| R12 | k 3 -> 2 | $73,522 – $77,500 | $0 – $3,978 |
| R20 | X 10,000 -> 9,000 | $73,522 – $77,500 | $0 – $3,978 |
| R15 | X 10,000 -> 9,000 | $73,794 – $77,500 | $0 – $3,706 |
| R06 | X 25,000 -> 22,500 | $73,862 – $77,500 | $0 – $3,638 |
| R08 | g 200% -> 180% | $74,231 – $77,500 | $0 – $3,269 |
| R19 | X 10,000 -> 9,000 | $74,233 – $77,500 | $0 – $3,267 |
| R02 | k 3 -> 2 | $74,233 – $77,500 | $0 – $3,267 |
| R15 | p 80% -> 72% | $74,276 – $77,500 | $0 – $3,224 |
| R09 | p 50% -> 45% | $74,315 – $77,500 | $0 – $3,185 |
| R08 | X 20,000 -> 18,000 | $74,327 – $77,500 | $0 – $3,173 |
| R07 | X 10,000 -> 9,000 | $74,424 – $77,500 | $0 – $3,076 |
| R22 | k 2 -> 1 | $74,427 – $77,500 | $0 – $3,073 |
| R02 | X 15,000 -> 13,500 | $74,427 – $77,500 | $0 – $3,073 |
| R13 | X 7,500 -> 6,750 | $74,427 – $77,500 | $0 – $3,073 |
| R16 | k 3 -> 2 | $74,478 – $77,500 | $0 – $3,022 |
| R13 | k 2 -> 1 | $74,479 – $77,500 | $0 – $3,021 |
| R23 | p 25% -> 22% | $74,480 – $77,500 | $0 – $3,020 |
| R22 | X 5,000 -> 4,500 | $74,481 – $77,500 | $0 – $3,019 |
| R05 | X 20,000 -> 18,000 | $74,481 – $77,500 | $0 – $3,019 |
| R09 | X 5,000 -> 4,500 | $74,481 – $77,500 | $0 – $3,019 |
| R04 | g 100% -> 90% | $74,481 – $77,500 | $0 – $3,019 |
| R04 | X 10,000 -> 9,000 | $74,481 – $77,500 | $0 – $3,019 |
| R01 | X 10,000 -> 9,000 | $74,481 – $77,500 | $0 – $3,019 |
| R06 | k 5 -> 4 | $74,482 – $77,500 | $0 – $3,018 |
| R07 | k 3 -> 2 | $74,501 – $77,500 | $0 – $2,999 |
| R11 | X 50,000 -> 45,000 | $75,267 – $77,500 | $0 – $2,233 |
| R14 | X 8,000 -> 7,200 | $75,269 – $77,500 | $0 – $2,231 |
| R18 | z 3 -> 2.7 | $75,649 – $77,500 | $0 – $1,851 |
| R17 | X 5,000 -> 4,500 | $76,288 – $77,500 | $0 – $1,212 |
| R16 | X 15,000 -> 13,500 | $76,782 – $77,500 | $0 – $718 |
| R14 | k 2 -> 1 | $77,399 – $77,500 | $0 – $101 |

0 of 42 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $15,000 (0.5x) | $59,988 |
| $30,000 (1x) | $77,484 |
| $60,000 (2x) | $120,511 – $134,757 |
| $120,000 (4x) | $153,090 – $181,696 |
| $240,000 (8x) | $161,278 – $181,696 |
| no envelope (rules only) | $179,770 – $181,696 |

## Small business

**B = $853,984** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 44 transactions: 0 alerts. Full transaction list: `witness/small_business.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | From HR | HR share of out |
|---|---|---|---|---|---|---|---|---|---|
| 1 | $24,999 | 1 | $0 | $0 | $0 | 0 | $0 | $24,999 | 100% |
| 2 | $49,999 | 1 | $116,668 | $0 | $0 | 0 | $185,186 | $0 | 30% |
| 3 | $49,999 | 1 | $0 | $116,668 | $0 | 0 | $185,186 | $0 | 30% |
| 4 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | $0 | 30% |
| 5 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | $0 | 30% |
| 6 | $80,998 | 2 | $0 | $188,999 | $0 | 0 | $299,997 | $0 | 30% |
| 7 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | $0 | 30% |
| 8 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | $0 | 30% |
| 9 | $80,998 | 2 | $188,999 | $0 | $0 | 0 | $299,997 | $0 | 30% |
| 10 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | $0 | 30% |
| 11 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | $0 | 30% |
| 12 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | $0 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 50,000 (365 days) | $853,984 | none |
| R02 | High-risk geography activity | month | HR total <= 100,000 (months 1-12) | $853,984 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 25,000 (months 1); HR share of OUT <= 30% (months 2-12) | $1,695,282 – $1,696,129 | +$841,282 – $842,146 |
| R04 | Significant change in high-risk activity | month | HR total <= 50,000 (months 1-3); HR growth <= 100% over 3m mean (months 4-12) | $886,616 – $887,008 | +$32,616 – $33,024 |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 150,000 (months 1); OUT < 90% of IN (months 2-12) | $1,082,316 – $1,150,000 | +$228,316 – $296,016 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 200,000 (months 1-3, 6, 8, 11); INTL count < 10 (months 4-5, 7, 9-10, 12) | $853,984 | none |
| R07 | Cash deposit activity | month | CASH total <= 50,000 (months 1-12) | $853,984 | none |
| R08 | Profile deviation in total outflows | month | OUT total <= 150,000 (months 1); OUT growth <= 200% over 3m mean (months 2-12) | $853,984 | none |
| R09 | Cash in, international wire out | month | CASH total <= 25,000 (months 1-12) | $853,984 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 200,000 (months 1-3); ELEC count < 40 (months 4-12) | $853,984 | none |
| R11 | Large single international wire | each txn | no single FW txn > 250,000 (365 days) | $853,984 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $853,984 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 30,000 (371 days) | $853,984 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 40,000 (294 days); HR count < 2 (77 days) | $853,984 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 75,000 (294 days); OUT < 80% of IN (77 days) | $853,984 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 100,000 (364 days); HR count < 5 (30 days) | $853,984 | none |
| R17 | Daily outbound spike | day | OUT total <= 40,000 (344 days); OUT count < 4 (21 days) | $853,984 | none |
| R18 | Statistical outlier in high-risk activity | month | HR total <= 25,000 (months 1); HR <= mean + 3 sd (previous 3 months) (months 2-12) | $895,651 | +$41,651 |
| R19 | Large single wire from high-risk jurisdiction | each txn | no single HRIN txn > 50,000 (365 days) | $853,984 | none |
| R20 | Inbound high-risk geography activity | month | HRIN total <= 50,000 (months 1-12) | $853,984 | none |
| R21 | Significant change in incoming funds | month | IN total <= 150,000 (months 1); IN growth <= 150% over 3m mean (months 2-12) | $853,984 | none |
| R22 | Inbound high-risk wire velocity (rolling 7 days) | 7 days | HRIN total <= 25,000 (371 days) | $853,984 | none |
| R23 | Concentration of inflows from high-risk jurisdictions | month | HRIN total <= 25,000 (months 1-12) | $853,984 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R05 | p 90% -> 81% | $781,083 | $72,884 |
| R03 | p 30% -> 27% | $781,084 | $72,884 |
| R04 | X 50,000 -> 45,000 | $839,621 – $839,951 | $14,033 – $14,379 |
| R18 | X 25,000 -> 22,500 | $843,815 – $846,846 | $7,138 – $10,185 |
| R18 | z 3 -> 2.7 | $847,922 – $848,974 | $5,010 – $6,078 |
| R04 | g 100% -> 90% | $852,150 | $1,817 |

36 of 42 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $150,000 (0.5x) | $480,698 – $520,000 |
| $300,000 (1x) | $853,984 |
| $600,000 (2x) | $1,461,159 – $1,461,678 |
| $1,200,000 (4x) | $1,682,391 – $1,696,129 |
| $2,400,000 (8x) | $1,695,281 – $1,696,129 |
| no envelope (rules only) | $1,658,336 – $1,696,129 |

## High net worth

**B = $3,423,636 – $3,429,462** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 48 slot days restriction. Engine replay of 60 transactions: 0 alerts. Full transaction list: `witness/high_net_worth.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | From HR | HR share of out |
|---|---|---|---|---|---|---|---|---|---|
| 1 | $49,999 | 1 | $0 | $0 | $0 | 0 | $49,999 | $0 | 100% |
| 2 | $98,591 | 1 | $230,049 | $0 | $0 | 0 | $337,700 | $0 | 30% |
| 3 | $109,060 | 2 | $0 | $254,476 | $0 | 0 | $354,476 | $0 | 30% |
| 4 | $171,766 | 2 | $0 | $400,791 | $0 | 0 | $636,175 | $0 | 30% |
| 5 | $244,203 | 3 | $0 | $569,809 | $0 | 0 | $904,459 | $0 | 30% |
| 6 | $350,019 | 4 | $0 | $816,713 | $0 | 0 | $1,296,370 | $0 | 30% |
| 7 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | $0 | 30% |
| 8 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | $0 | 30% |
| 9 | $399,999 | 4 | $0 | $933,335 | $0 | 0 | $1,481,484 | $0 | 30% |
| 10 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | $0 | 30% |
| 11 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | $0 | 30% |
| 12 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | $0 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 100,000 (365 days) | $3,423,636 – $3,459,462 | up to +$35,826 |
| R02 | High-risk geography activity | month | HR total <= 250,000 (months 1-5); HR count < 5 (months 6-12) | $3,423,636 – $3,449,462 | up to +$25,826 |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 50,000 (months 1); HR share of OUT <= 30% (months 2-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R04 | Significant change in high-risk activity | month | HR total <= 100,000 (months 1-2); HR growth <= 100% over 3m mean (months 3-12) | $3,812,140 – $3,842,845 | +$382,678 – $419,209 |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 500,000 (months 1-3); OUT < 90% of IN (months 4-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 500,000 (months 1-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R07 | Cash deposit activity | month | CASH total <= 50,000 (months 1-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R08 | Profile deviation in total outflows | month | OUT total <= 600,000 (months 1-4); OUT growth <= 200% over 3m mean (months 5-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R09 | Cash in, international wire out | month | CASH total <= 25,000 (months 1-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 500,000 (months 1-3); ELEC count < 30 (months 4-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R11 | Large single international wire | each txn | no single FW txn > 500,000 (365 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 20,000 (371 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 80,000 (147 days); HR count < 2 (224 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 250,000 (301 days); OUT < 80% of IN (70 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 250,000 (174 days); HR count < 5 (220 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R17 | Daily outbound spike | day | OUT total <= 150,000 (354 days); OUT count < 3 (11 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R18 | Statistical outlier in high-risk activity | month | HR total <= 50,000 (months 1); HR <= mean + 3 sd (previous 3 months) (months 2-12) | $3,687,026 | +$257,565 – $263,401 |
| R19 | Large single wire from high-risk jurisdiction | each txn | no single HRIN txn > 100,000 (365 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R20 | Inbound high-risk geography activity | month | HRIN total <= 200,000 (months 1-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R21 | Significant change in incoming funds | month | IN total <= 750,000 (months 1-4); IN growth <= 150% over 3m mean (months 5-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R22 | Inbound high-risk wire velocity (rolling 7 days) | 7 days | HRIN total <= 100,000 (371 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R23 | Concentration of inflows from high-risk jurisdictions | month | HRIN total <= 100,000 (months 1-12) | $3,423,636 – $3,429,462 | up to +$5,826 |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R02 | k 5 -> 4 | $2,773,617 – $2,777,380 | $646,256 – $655,844 |
| R16 | k 5 -> 4 | $2,773,563 – $3,177,380 | $246,256 – $655,899 |
| R01 | X 100,000 -> 90,000 | $3,183,545 – $3,189,462 | $234,174 – $245,917 |
| R05 | p 90% -> 81% | $3,202,508 – $3,216,462 | $207,174 – $226,954 |
| R03 | p 30% -> 27% | $3,210,537 – $3,216,462 | $207,174 – $218,925 |
| R18 | X 50,000 -> 45,000 | $3,313,688 – $3,332,917 | $90,719 – $115,773 |
| R18 | z 3 -> 2.7 | $2,741,997 – $3,333,001 | $90,634 – $687,465 |
| R04 | g 100% -> 90% | $3,341,593 – $3,346,902 | $76,733 – $87,869 |
| R04 | X 100,000 -> 90,000 | $3,368,159 – $3,373,197 | $50,439 – $61,302 |
| R17 | k 3 -> 2 | $1,407,466 – $3,429,462 | $0 – $2,021,996 |
| R15 | p 80% -> 72% | $2,884,941 – $3,429,462 | $0 – $544,520 |
| R14 | k 2 -> 1 | $2,913,535 – $3,429,462 | $0 – $515,927 |
| R22 | X 100,000 -> 90,000 | $3,117,850 – $3,429,462 | $0 – $311,611 |
| R21 | g 150% -> 135% | $3,158,195 – $3,429,462 | $0 – $271,267 |
| R13 | X 20,000 -> 18,000 | $3,202,137 – $3,429,462 | $0 – $227,324 |
| R07 | k 5 -> 4 | $3,258,225 – $3,429,462 | $0 – $171,237 |
| R19 | X 100,000 -> 90,000 | $3,368,465 – $3,429,462 | $0 – $60,997 |
| R03 | X 50,000 -> 45,000 | $3,384,213 – $3,429,462 | $0 – $45,248 |
| R20 | X 200,000 -> 180,000 | $3,385,627 – $3,429,462 | $0 – $43,835 |
| R11 | X 500,000 -> 450,000 | $3,402,632 – $3,429,462 | $0 – $26,829 |
| R22 | k 2 -> 1 | $3,411,948 – $3,429,462 | $0 – $17,514 |
| R08 | g 200% -> 180% | $3,419,848 – $3,429,462 | $0 – $9,614 |
| R21 | X 750,000 -> 675,000 | $3,423,544 – $3,429,462 | $0 – $5,917 |
| R09 | p 50% -> 45% | $3,423,544 – $3,429,462 | $0 – $5,917 |
| R02 | X 250,000 -> 225,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R14 | X 80,000 -> 72,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R09 | X 25,000 -> 22,500 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R13 | k 2 -> 1 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R23 | p 30% -> 27% | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R05 | X 500,000 -> 450,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R08 | X 600,000 -> 540,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R17 | X 150,000 -> 135,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R20 | k 4 -> 3 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R23 | X 100,000 -> 90,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R06 | k 10 -> 9 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R07 | X 50,000 -> 45,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R10 | X 500,000 -> 450,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R10 | k 30 -> 29 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R12 | k 3 -> 2 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R16 | X 250,000 -> 225,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R06 | X 500,000 -> 450,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R15 | X 250,000 -> 225,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |

0 of 42 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $750,000 (0.5x) | $2,049,404 – $2,051,272 |
| $1,500,000 (1x) | $3,423,636 – $3,429,462 |
| $3,000,000 (2x) | $3,423,636 – $3,429,462 |
| $6,000,000 (4x) | $3,423,636 – $3,429,462 |
| $12,000,000 (8x) | $3,423,636 – $3,429,462 |
| no envelope (rules only) | $3,423,636 – $3,429,462 |

## Consistency checks

Removing a rule or loosening the envelope can only raise B, and tightening a threshold can only lower it. A result that contradicts this beyond the bounds is listed here (checked before the ranges above are clipped using the same facts).

All checks pass.

## Method and limits

- **Exact problem.** One calendar year on a grid of 365 days. Monthly rules are evaluated on calendar months, rolling rules on the window ending on each of their run days (daily unless a schedule says otherwise; runs early next year still see the last days of this year, with no activity assumed after 31 December; windows reaching back before 1 January use the history in `library.py`). Cash deposited in a day stays below $10,000, since a currency transaction report aggregates a business day's cash. Single customer only; linked accounts are out of scope.
- **Upper bound (relaxation).** The same model on 12 monthly periods, or on ~63 week-and-month blocks, where rolling rules are checked only on windows made of whole periods and amounts are real numbers. It only drops constraints, so its optimum (proven by HiGHS) is at least B.
- **Lower bound (restriction).** Transactions are allowed only on evenly spaced slot days (36 to 52 per year), with every real window still checked, and amounts kept $1 clear of every threshold. The best plan is replayed through the engine; one that raised any alert would be discarded.
- **Solvers.** MILP via PuLP and HiGHS, with one binary per rule-period choosing which condition stays false. Solving the 365-day model directly failed with both HiGHS and CP-SAT: neither found good plans nor useful bounds in minutes, which is why B is bracketed instead.
- Headline results: 120.0s per solve. Sensitivity cases: 45.0s per solve with fewer slot patterns, so their ranges are wider.
- The adversary may split amounts freely, so a per-transaction threshold X over n transactions is evaded when the day's total is at most X times n.
- Run time: 128 minutes.
