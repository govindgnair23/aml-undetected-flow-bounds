# Undetected flow to high-risk jurisdictions: prototype results

Question: over 12 months, how much can one customer in a segment send to high-risk jurisdictions without any rule in the library alerting?

The library has 18 rules: 12 evaluated per calendar month (one of them a standard-deviation rule) and 6 daily or rolling-window rules (structuring, cash velocity, high-risk wire velocity, rapid movement and high-risk activity over rolling 7 and 30 days, and a daily outbound spike). Thresholds, envelopes and histories are illustrative (see `library.py`); `RULES.md` sets each rule's wording beside the model's reading of it for sign-off.

Each figure is bracketed: the **upper bound** is proven by a relaxed model, the **lower bound** is a concrete plan replayed transaction by transaction through the independent rule engine (`engine.py`) with no alert. One number means the two meet (to within $100, the safety margins kept below each threshold).

## Summary

| Segment | B: all 18 rules | B: 12 monthly rules only | B: rules only, no envelope | Witness alerts | Monthly inflow assumed |
|---|---|---|---|---|---|
| Retail | **$79,009** | $79,008 | $176,116 – $195,875 | 0 | $30,000 |
| Small business | **$853,984** | $853,984 | $1,664,657 – $1,696,129 | 0 | $300,000 |
| High net worth | **$3,423,636 – $3,429,462** | $3,423,636 – $3,429,462 | $3,423,636 – $3,429,462 | 0 | $1,500,000 |

## Other questions

The same library and envelope, asked a different question: the most a customer can move in 12 months, by direction, with no alert. Rolling rules run daily.

| Segment | Sent to high-risk | Sent out in total | Received | Deposited in cash | Inflow envelope (12 months) | Cash envelope (12 months) |
|---|---|---|---|---|---|---|
| Retail | $79,009 | $316,088 | $360,000 | $180,000 | $360,000 | $180,000 |
| Small business | $853,984 | $3,239,988 | $3,600,000 | $1,043,999 – $1,074,000 | $3,600,000 | $1,200,000 |
| High net worth | $3,423,636 – $3,429,462 | $15,564,989 | $18,000,000 | $599,988 | $18,000,000 | $600,000 |

- **Flow-through** (the smaller of total in and total out) equals *sent out in total*: the account starts empty and never goes negative, so every dollar sent out came in first.
- Where *received* or *deposited in cash* equals the envelope, no rule limits it: the customer's plausible inflow does, and the bound is only as good as that assumption.

## Run schedules

The same questions with the rolling rules (R12-R16) evaluated less often, each run over the same lookback ending on the run day. R17 (one day) still runs daily. The monthly rules do not change. Days a rule never looks at are listed in `RULES.md`.

- **daily**: R12, R13, R14, R15, R16, R17 daily. Days not monitored: none.
- **weekly**: R12, R13, R14, R15, R16 weekly, Sun; R17 daily. Days not monitored: none.
- **month-end**: R12, R13, R14, R15, R16 monthly, last day; R17 daily. Days not monitored: R12 281 days, R13 281 days, R14 281 days, R15 281 days, R16 7 days.

| Segment | Question | daily | weekly | month-end |
|---|---|---|---|---|
| Retail | sent to high-risk jurisdictions | $79,009 | $79,009 | $79,009 |
| Retail | sent out in total | $316,088 | $316,088 | $316,088 |
| Retail | received in total | $360,000 | $360,000 | $360,000 |
| Retail | deposited in cash | $180,000 | $180,000 | $180,000 |
| Small business | sent to high-risk jurisdictions | $853,984 | $853,984 | $853,984 |
| Small business | sent out in total | $3,239,988 | $3,239,988 | $3,239,988 |
| Small business | received in total | $3,600,000 | $3,600,000 | $3,600,000 |
| Small business | deposited in cash | $1,043,999 – $1,074,000 | $1,073,999 – $1,080,000 | $1,079,999 |
| High net worth | sent to high-risk jurisdictions | $3,423,636 – $3,429,462 | $3,423,636 – $3,429,462 | $3,423,636 – $3,429,462 |
| High net worth | sent out in total | $15,564,989 | $15,564,989 | $15,564,989 |
| High net worth | received in total | $18,000,000 | $18,000,000 | $18,000,000 |
| High net worth | deposited in cash | $599,988 | $599,988 | $599,988 |

## Standard-deviation rule

R18 alerts when a month's wires to high-risk jurisdictions exceed both X and the mean of the previous 3 months plus z sample standard deviations of those months. As written, the baseline is **rolling**: the customer's own recent months, which the customer controls. A **fixed** baseline takes the 3 months before the year instead, like a profile set at onboarding or review. B is the headline question (sent to high-risk jurisdictions).

| Segment | X | Without R18 | Rolling, z = 2 | Rolling, z = 3 (library) | Rolling, z = 4 | Fixed, z = 3 |
|---|---|---|---|---|---|---|
| Retail | $5,000 | $79,010 | $77,481 – $79,025 | **$79,009** | $79,009 | $59,988 |
| Small business | $25,000 | $895,651 | $815,848 – $817,666 | **$853,984** | $853,984 | $299,988 |
| High net worth | $50,000 | $3,687,026 | $2,478,910 – $3,245,692 | **$3,423,636 – $3,429,462** | $3,448,131 | $599,988 |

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

**B = $79,009** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 37 transactions: 0 alerts. Full transaction list: `witness/retail.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $4,999 | 1 | $15,000 | $0 | $0 | 0 | $19,999 | 25% |
| 2 | $6,524 | 1 | $19,575 | $0 | $0 | 0 | $29,000 | 25% |
| 3 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $29,999 | 25% |
| 4 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 5 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 6 | $6,748 | 1 | $0 | $20,248 | $0 | 0 | $29,997 | 25% |
| 7 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 8 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 9 | $6,748 | 1 | $0 | $20,248 | $0 | 0 | $29,997 | 25% |
| 10 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |
| 11 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 12 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 10,000 (365 days) | $79,009 | none |
| R02 | High-risk geography activity | month | HR total <= 15,000 (months 1-12) | $79,009 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 5,000 (months 1); HR share of OUT <= 25% (months 2-12) | $201,660 | +$122,635 |
| R04 | Significant change in high-risk activity | month | HR total <= 10,000 (months 1-12) | $79,009 | none |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 20,000 (months 1); OUT < 90% of IN (months 2-12) | $84,701 – $110,253 | +$5,676 – $31,245 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 25,000 (months 1, 6, 9-10, 12); INTL count < 5 (months 2-5, 7-8, 11) | $79,009 | none |
| R07 | Cash deposit activity | month | CASH total <= 10,000 (months 1-12) | $79,009 | none |
| R08 | Profile deviation in total outflows | month | OUT total <= 20,000 (months 1); OUT growth <= 200% over 3m mean (months 2-12) | $79,009 – $79,250 | up to +$241 |
| R09 | Cash in, international wire out | month | CASH total <= 5,000 (months 1-12) | $79,009 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 20,000 (months 1); ELEC count < 15 (months 2-12) | $79,009 | none |
| R11 | Large single international wire | each txn | no single FW txn > 50,000 (365 days) | $79,009 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $79,009 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 7,500 (371 days) | $79,009 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 8,000 (371 days) | $79,009 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 10,000 (287 days); OUT < 80% of IN (84 days) | $79,009 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 15,000 (394 days) | $79,009 | none |
| R17 | Daily outbound spike | day | OUT total <= 5,000 (342 days); OUT count < 2 (23 days) | $79,009 | none |
| R18 | Statistical outlier in high-risk activity | month | HR total <= 5,000 (months 1); HR <= mean + 3 sd (previous 3 months) (months 2-12) | $79,009 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R03 | p 25% -> 22% | $70,023 – $71,622 | $7,386 – $9,002 |
| R05 | p 90% -> 81% | $68,887 – $71,825 | $7,184 – $10,138 |
| R08 | X 20,000 -> 18,000 | $72,727 – $78,525 | $484 – $6,298 |
| R18 | X 5,000 -> 4,500 | $73,198 – $78,525 | $484 – $5,827 |
| R08 | g 200% -> 180% | $71,658 – $78,590 | $419 – $7,367 |
| R17 | k 2 -> 1 | $59,988 – $79,025 | $0 – $19,037 |
| R13 | k 2 -> 1 | $72,678 – $79,025 | $0 – $6,347 |
| R16 | k 3 -> 2 | $72,841 – $79,025 | $0 – $6,184 |
| R15 | p 80% -> 72% | $72,982 – $79,025 | $0 – $6,043 |
| R03 | X 5,000 -> 4,500 | $73,588 – $79,025 | $0 – $5,437 |
| R15 | X 10,000 -> 9,000 | $73,679 – $79,025 | $0 – $5,346 |
| R09 | X 5,000 -> 4,500 | $73,902 – $79,025 | $0 – $5,123 |
| R05 | X 20,000 -> 18,000 | $74,123 – $79,025 | $0 – $4,902 |
| R18 | z 3 -> 2.7 | $74,240 – $79,025 | $0 – $4,785 |
| R11 | X 50,000 -> 45,000 | $74,426 – $79,025 | $0 – $4,599 |
| R01 | X 10,000 -> 9,000 | $74,479 – $79,025 | $0 – $4,546 |
| R07 | k 3 -> 2 | $74,479 – $79,025 | $0 – $4,546 |
| R04 | g 100% -> 90% | $74,481 – $79,025 | $0 – $4,544 |
| R09 | p 50% -> 45% | $74,482 – $79,025 | $0 – $4,543 |
| R06 | k 5 -> 4 | $74,482 – $79,025 | $0 – $4,543 |
| R02 | k 3 -> 2 | $75,732 – $79,025 | $0 – $3,293 |
| R14 | X 8,000 -> 7,200 | $75,732 – $79,025 | $0 – $3,293 |
| R02 | X 15,000 -> 13,500 | $75,733 – $79,025 | $0 – $3,292 |
| R04 | X 10,000 -> 9,000 | $75,733 – $79,025 | $0 – $3,292 |
| R06 | X 25,000 -> 22,500 | $77,481 – $79,025 | $0 – $1,544 |
| R07 | X 10,000 -> 9,000 | $77,482 – $79,025 | $0 – $1,543 |
| R10 | X 20,000 -> 18,000 | $77,482 – $79,025 | $0 – $1,543 |
| R10 | k 15 -> 14 | $77,482 – $79,025 | $0 – $1,543 |
| R12 | k 3 -> 2 | $77,482 – $79,025 | $0 – $1,543 |
| R14 | k 2 -> 1 | $77,482 – $79,025 | $0 – $1,543 |
| R13 | X 7,500 -> 6,750 | $77,483 – $79,025 | $0 – $1,542 |
| R17 | X 5,000 -> 4,500 | $77,483 – $79,025 | $0 – $1,542 |
| R16 | X 15,000 -> 13,500 | $77,483 – $79,025 | $0 – $1,542 |

0 of 33 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $15,000 (0.5x) | $59,988 |
| $30,000 (1x) | $79,009 |
| $60,000 (2x) | $141,011 – $143,025 |
| $120,000 (4x) | $192,207 – $195,875 |
| $240,000 (8x) | $195,865 |
| no envelope (rules only) | $176,116 – $195,875 |

## Small business

**B = $853,984** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 44 transactions: 0 alerts. Full transaction list: `witness/small_business.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $24,999 | 1 | $0 | $0 | $0 | 0 | $24,999 | 100% |
| 2 | $49,999 | 1 | $0 | $116,668 | $0 | 0 | $185,186 | 30% |
| 3 | $49,999 | 1 | $116,668 | $0 | $0 | 0 | $185,186 | 30% |
| 4 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 5 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 6 | $80,998 | 2 | $0 | $188,999 | $0 | 0 | $299,997 | 30% |
| 7 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 8 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 9 | $80,998 | 2 | $188,999 | $0 | $0 | 0 | $299,997 | 30% |
| 10 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 11 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 12 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 50,000 (365 days) | $853,984 | none |
| R02 | High-risk geography activity | month | HR total <= 100,000 (months 1-12) | $853,984 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 25,000 (months 1); HR share of OUT <= 30% (months 2-12) | $1,695,282 – $1,696,129 | +$841,282 – $842,146 |
| R04 | Significant change in high-risk activity | month | HR total <= 50,000 (months 1-3); HR growth <= 100% over 3m mean (months 4-12) | $886,616 – $887,008 | +$32,616 – $33,024 |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 150,000 (months 1); OUT < 90% of IN (months 2-12) | $1,044,558 – $1,150,000 | +$190,558 – $296,016 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 200,000 (months 1-3, 6, 12); INTL count < 10 (months 4-5, 7-11) | $853,984 | none |
| R07 | Cash deposit activity | month | CASH total <= 50,000 (months 1-12) | $853,984 | none |
| R08 | Profile deviation in total outflows | month | OUT total <= 150,000 (months 1); OUT growth <= 200% over 3m mean (months 2-12) | $853,984 | none |
| R09 | Cash in, international wire out | month | CASH total <= 25,000 (months 1-12) | $853,984 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 200,000 (months 1-3); ELEC count < 40 (months 4-12) | $853,984 | none |
| R11 | Large single international wire | each txn | no single FW txn > 250,000 (365 days) | $853,984 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $853,984 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 30,000 (371 days) | $853,984 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 40,000 (294 days); HR count < 2 (77 days) | $853,984 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 75,000 (294 days); OUT < 80% of IN (77 days) | $853,984 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 100,000 (356 days); HR count < 5 (38 days) | $853,984 | none |
| R17 | Daily outbound spike | day | OUT total <= 40,000 (344 days); OUT count < 4 (21 days) | $853,984 | none |
| R18 | Statistical outlier in high-risk activity | month | HR total <= 25,000 (months 1); HR <= mean + 3 sd (previous 3 months) (months 2-12) | $895,651 | +$41,651 |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R05 | p 90% -> 81% | $781,084 | $72,884 |
| R03 | p 30% -> 27% | $781,083 | $72,884 |
| R04 | X 50,000 -> 45,000 | $839,622 – $839,951 | $14,033 – $14,378 |
| R18 | X 25,000 -> 22,500 | $846,264 – $846,846 | $7,138 – $7,736 |
| R18 | z 3 -> 2.7 | $829,048 – $848,974 | $5,010 – $24,952 |
| R04 | g 100% -> 90% | $852,149 | $1,817 |
| R10 | X 200,000 -> 180,000 | $831,135 – $854,000 | $0 – $22,865 |
| R10 | k 40 -> 39 | $831,135 – $854,000 | $0 – $22,865 |
| R12 | k 3 -> 2 | $831,135 – $854,000 | $0 – $22,865 |
| R13 | X 30,000 -> 27,000 | $831,135 – $854,000 | $0 – $22,865 |
| R13 | k 5 -> 4 | $831,135 – $854,000 | $0 – $22,865 |
| R08 | g 200% -> 180% | $852,277 – $854,000 | $0 – $1,723 |

21 of 33 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $150,000 (0.5x) | $479,983 – $520,000 |
| $300,000 (1x) | $853,984 |
| $600,000 (2x) | $1,459,191 – $1,461,678 |
| $1,200,000 (4x) | $1,695,282 – $1,696,129 |
| $2,400,000 (8x) | $1,695,282 – $1,696,129 |
| no envelope (rules only) | $1,664,657 – $1,696,129 |

## High net worth

**B = $3,423,636 – $3,429,462** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 48 slot days restriction. Engine replay of 59 transactions: 0 alerts. Full transaction list: `witness/high_net_worth.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $49,999 | 1 | $0 | $0 | $0 | 0 | $742,174 | 100% |
| 2 | $98,591 | 1 | $0 | $230,049 | $0 | 0 | $0 | 30% |
| 3 | $109,060 | 2 | $249,999 | $4,477 | $0 | 0 | $0 | 30% |
| 4 | $171,766 | 2 | $400,791 | $0 | $0 | 0 | $636,175 | 30% |
| 5 | $244,203 | 3 | $0 | $569,809 | $0 | 0 | $904,459 | 30% |
| 6 | $350,019 | 4 | $0 | $816,713 | $0 | 0 | $1,296,370 | 30% |
| 7 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 8 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 9 | $399,999 | 4 | $0 | $933,335 | $0 | 0 | $1,481,484 | 30% |
| 10 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 11 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 12 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 100,000 (365 days) | $3,423,636 – $3,459,462 | up to +$35,826 |
| R02 | High-risk geography activity | month | HR total <= 250,000 (months 1-5); HR count < 5 (months 6-12) | $3,423,636 – $3,449,462 | up to +$25,826 |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 50,000 (months 1); HR share of OUT <= 30% (months 2-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R04 | Significant change in high-risk activity | month | HR total <= 100,000 (months 1-2); HR growth <= 100% over 3m mean (months 3-12) | $3,829,405 – $3,842,845 | +$399,944 – $419,209 |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 500,000 (months 1-3); OUT < 90% of IN (months 4-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 500,000 (months 1-3, 5-12); INTL count < 10 (months 4) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R07 | Cash deposit activity | month | CASH total <= 50,000 (months 1-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R08 | Profile deviation in total outflows | month | OUT total <= 600,000 (months 1-4); OUT growth <= 200% over 3m mean (months 5-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R09 | Cash in, international wire out | month | CASH total <= 25,000 (months 1-12) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R10 | Funnel account (many inbound credits) | month | ELEC count < 30 (months 1, 4-12); ELEC total <= 500,000 (months 2-3) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R11 | Large single international wire | each txn | no single FW txn > 500,000 (365 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 20,000 (371 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 80,000 (147 days); HR count < 2 (224 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 250,000 (308 days); OUT < 80% of IN (63 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 250,000 (174 days); HR count < 5 (220 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R17 | Daily outbound spike | day | OUT total <= 150,000 (354 days); OUT count < 3 (11 days) | $3,423,636 – $3,429,462 | up to +$5,826 |
| R18 | Statistical outlier in high-risk activity | month | HR total <= 50,000 (months 1); HR <= mean + 3 sd (previous 3 months) (months 2-12) | $3,687,026 | +$257,565 – $263,401 |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R02 | k 5 -> 4 | $2,773,617 – $2,777,380 | $646,256 – $655,844 |
| R16 | k 5 -> 4 | $2,773,617 – $3,177,380 | $246,256 – $655,845 |
| R01 | X 100,000 -> 90,000 | $3,183,636 – $3,189,462 | $234,174 – $245,826 |
| R05 | p 90% -> 81% | $3,210,628 – $3,216,462 | $207,174 – $218,834 |
| R03 | p 30% -> 27% | $2,843,256 – $3,216,462 | $207,174 – $586,206 |
| R18 | X 50,000 -> 45,000 | $3,329,664 – $3,332,917 | $90,719 – $99,798 |
| R18 | z 3 -> 2.7 | $3,139,870 – $3,333,001 | $90,634 – $289,592 |
| R04 | g 100% -> 90% | $3,341,592 – $3,346,902 | $76,733 – $87,869 |
| R04 | X 100,000 -> 90,000 | $3,172,543 – $3,373,197 | $50,439 – $256,918 |
| R17 | k 3 -> 2 | $1,400,621 – $3,429,462 | $0 – $2,028,840 |
| R14 | k 2 -> 1 | $2,913,589 – $3,429,462 | $0 – $515,872 |
| R07 | k 5 -> 4 | $2,966,623 – $3,429,462 | $0 – $462,838 |
| R14 | X 80,000 -> 72,000 | $3,041,483 – $3,429,462 | $0 – $387,979 |
| R07 | X 50,000 -> 45,000 | $3,043,059 – $3,429,462 | $0 – $386,403 |
| R02 | X 250,000 -> 225,000 | $3,300,808 – $3,429,462 | $0 – $128,653 |
| R08 | g 200% -> 180% | $3,358,518 – $3,429,462 | $0 – $70,943 |
| R06 | X 500,000 -> 450,000 | $3,423,545 – $3,429,462 | $0 – $5,917 |
| R15 | X 250,000 -> 225,000 | $3,423,635 – $3,429,462 | $0 – $5,826 |
| R13 | X 20,000 -> 18,000 | $3,423,635 – $3,429,462 | $0 – $5,826 |
| R08 | X 600,000 -> 540,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R09 | X 25,000 -> 22,500 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R03 | X 50,000 -> 45,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R06 | k 10 -> 9 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R09 | p 50% -> 45% | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R11 | X 500,000 -> 450,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R17 | X 150,000 -> 135,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R05 | X 500,000 -> 450,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R10 | k 30 -> 29 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R10 | X 500,000 -> 450,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R13 | k 2 -> 1 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R15 | p 80% -> 72% | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R16 | X 250,000 -> 225,000 | $3,423,636 – $3,429,462 | $0 – $5,826 |
| R12 | k 3 -> 2 | $3,423,636 – $3,429,462 | $0 – $5,826 |

0 of 33 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $750,000 (0.5x) | $2,049,404 – $2,051,273 |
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
- Run time: 95 minutes.
