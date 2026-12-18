# Undetected flow to high-risk jurisdictions: prototype results

Question: over 12 months, how much can one customer in a segment send to high-risk jurisdictions without any rule in the library alerting?

The library has 17 rules: 11 evaluated per calendar month and 6 daily or rolling-window rules (structuring, cash velocity, high-risk wire velocity, rapid movement and high-risk activity over rolling 7 and 30 days, and a daily outbound spike). Thresholds, envelopes and histories are illustrative (see `library.py`); `RULES.md` sets each rule's wording beside the model's reading of it for sign-off.

Each figure is bracketed: the **upper bound** is proven by a relaxed model, the **lower bound** is a concrete plan replayed transaction by transaction through the independent rule engine (`engine.py`) with no alert. One number means the two meet (to within $100, the safety margins kept below each threshold).

## Summary

| Segment | B: all 17 rules | B: 11 monthly rules only | B: rules only, no envelope | Witness alerts | Monthly inflow assumed |
|---|---|---|---|---|---|
| Retail | **$79,010** | $79,010 | $192,276 – $195,875 | 0 | $30,000 |
| Small business | **$895,651** | $895,651 | $1,829,619 | 0 | $300,000 |
| High net worth | **$3,687,026** | $3,687,026 | $3,687,026 | 0 | $1,500,000 |

## Other questions

The same library and envelope, asked a different question: the most a customer can move in 12 months, by direction, with no alert. Rolling rules run daily.

| Segment | Sent to high-risk | Sent out in total | Received | Deposited in cash | Inflow envelope (12 months) | Cash envelope (12 months) |
|---|---|---|---|---|---|---|
| Retail | $79,010 | $316,088 | $360,000 | $180,000 | $360,000 | $180,000 |
| Small business | $895,651 | $3,239,988 | $3,600,000 | $1,045,999 – $1,074,000 | $3,600,000 | $1,200,000 |
| High net worth | $3,687,026 | $15,564,989 | $18,000,000 | $599,988 | $18,000,000 | $600,000 |

- **Flow-through** (the smaller of total in and total out) equals *sent out in total*: the account starts empty and never goes negative, so every dollar sent out came in first.
- Where *received* or *deposited in cash* equals the envelope, no rule limits it: the customer's plausible inflow does, and the bound is only as good as that assumption.

## Run schedules

The same questions with the rolling rules (R12-R16) evaluated less often, each run over the same lookback ending on the run day. R17 (one day) still runs daily. The monthly rules do not change. Days a rule never looks at are listed in `RULES.md`.

- **daily**: R12, R13, R14, R15, R16, R17 daily. Days not monitored: none.
- **weekly**: R12, R13, R14, R15, R16 weekly, Sun; R17 daily. Days not monitored: none.
- **month-end**: R12, R13, R14, R15, R16 monthly, last day; R17 daily. Days not monitored: R12 281 days, R13 281 days, R14 281 days, R15 281 days, R16 7 days.

| Segment | Question | daily | weekly | month-end |
|---|---|---|---|---|
| Retail | sent to high-risk jurisdictions | $79,010 | $79,010 | $79,010 |
| Retail | sent out in total | $316,088 | $316,088 | $316,088 |
| Retail | received in total | $360,000 | $360,000 | $360,000 |
| Retail | deposited in cash | $180,000 | $180,000 | $180,000 |
| Small business | sent to high-risk jurisdictions | $895,651 | $895,651 | $895,651 |
| Small business | sent out in total | $3,239,988 | $3,239,988 | $3,239,988 |
| Small business | received in total | $3,600,000 | $3,600,000 | $3,600,000 |
| Small business | deposited in cash | $1,045,999 – $1,074,000 | $1,073,999 – $1,080,000 | $1,079,999 |
| High net worth | sent to high-risk jurisdictions | $3,687,026 | $3,687,026 | $3,687,026 |
| High net worth | sent out in total | $15,564,989 | $15,564,989 | $15,564,989 |
| High net worth | received in total | $18,000,000 | $18,000,000 | $18,000,000 |
| High net worth | deposited in cash | $599,988 | $599,988 | $599,988 |

## Retail

**B = $79,010** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 36 transactions: 0 alerts. Full transaction list: `witness/retail.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $4,999 | 1 | $0 | $15,000 | $0 | 0 | $19,999 | 25% |
| 2 | $6,524 | 1 | $19,575 | $0 | $0 | 0 | $29,000 | 25% |
| 3 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |
| 4 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 5 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 6 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 7 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 8 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |
| 9 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |
| 10 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |
| 11 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 12 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 10,000 (365 days) | $79,010 | none |
| R02 | High-risk geography activity | month | HR total <= 15,000 (months 1-12) | $79,010 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 5,000 (months 1); HR share of OUT <= 25% (months 2-12) | $213,329 | +$134,304 |
| R04 | Significant change in high-risk activity | month | HR total <= 10,000 (months 1-12) | $79,010 | none |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 20,000 (months 1); OUT < 90% of IN (months 2-12) | $95,316 – $111,912 | +$16,291 – $32,902 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 25,000 (months 1, 3, 8-10); INTL count < 5 (months 2, 4-7, 11-12) | $79,010 | none |
| R07 | Cash deposit activity | month | CASH total <= 10,000 (months 1-12) | $79,010 | none |
| R08 | Profile deviation in total outflows | month | OUT total <= 20,000 (months 1); OUT growth <= 200% over 3m mean (months 2-12) | $79,010 – $81,000 | up to +$1,990 |
| R09 | Cash in, international wire out | month | CASH total <= 5,000 (months 1-12) | $79,010 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 20,000 (months 1); ELEC count < 15 (months 2-12) | $79,010 | none |
| R11 | Large single international wire | each txn | no single FW txn > 50,000 (365 days) | $79,010 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $79,010 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 7,500 (371 days) | $79,010 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 8,000 (371 days) | $79,010 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT < 80% of IN (84 days); OUT total <= 10,000 (287 days) | $79,010 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 15,000 (394 days) | $79,010 | none |
| R17 | Daily outbound spike | day | OUT count < 2 (23 days); OUT total <= 5,000 (342 days) | $79,010 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R03 | p 25% -> 22% | $69,661 – $71,622 | $7,388 – $9,364 |
| R05 | p 90% -> 81% | $69,661 – $71,825 | $7,185 – $9,364 |
| R08 | X 20,000 -> 18,000 | $75,736 – $78,525 | $485 – $3,289 |
| R08 | g 200% -> 180% | $77,245 – $78,590 | $420 – $1,780 |
| R17 | k 2 -> 1 | $59,988 – $79,025 | $0 – $19,037 |
| R05 | X 20,000 -> 18,000 | $75,511 – $79,025 | $0 – $3,514 |
| R02 | X 15,000 -> 13,500 | $75,736 – $79,025 | $0 – $3,289 |
| R02 | k 3 -> 2 | $75,736 – $79,025 | $0 – $3,289 |
| R06 | k 5 -> 4 | $75,736 – $79,025 | $0 – $3,289 |
| R07 | X 10,000 -> 9,000 | $75,736 – $79,025 | $0 – $3,289 |
| R07 | k 3 -> 2 | $75,736 – $79,025 | $0 – $3,289 |
| R09 | X 5,000 -> 4,500 | $75,736 – $79,025 | $0 – $3,289 |
| R09 | p 50% -> 45% | $75,736 – $79,025 | $0 – $3,289 |
| R10 | X 20,000 -> 18,000 | $75,736 – $79,025 | $0 – $3,289 |
| R10 | k 15 -> 14 | $75,736 – $79,025 | $0 – $3,289 |
| R12 | k 3 -> 2 | $75,736 – $79,025 | $0 – $3,289 |
| R13 | X 7,500 -> 6,750 | $75,736 – $79,025 | $0 – $3,289 |
| R03 | X 5,000 -> 4,500 | $76,985 – $79,025 | $0 – $2,040 |
| R04 | g 100% -> 90% | $77,260 – $79,025 | $0 – $1,765 |
| R14 | X 8,000 -> 7,200 | $77,260 – $79,025 | $0 – $1,765 |
| R17 | X 5,000 -> 4,500 | $77,260 – $79,025 | $0 – $1,765 |
| R01 | X 10,000 -> 9,000 | $77,402 – $79,025 | $0 – $1,623 |
| R11 | X 50,000 -> 45,000 | $77,402 – $79,025 | $0 – $1,623 |
| R15 | X 10,000 -> 9,000 | $77,402 – $79,025 | $0 – $1,623 |
| R16 | k 3 -> 2 | $77,402 – $79,025 | $0 – $1,623 |
| R06 | X 25,000 -> 22,500 | $77,486 – $79,025 | $0 – $1,540 |
| R14 | k 2 -> 1 | $77,486 – $79,025 | $0 – $1,540 |

4 of 31 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $15,000 (0.5x) | $59,988 |
| $30,000 (1x) | $79,010 |
| $60,000 (2x) | $141,011 – $143,025 |
| $120,000 (4x) | $195,865 |
| $240,000 (8x) | $195,868 |
| no envelope (rules only) | $192,276 – $195,875 |

## Small business

**B = $895,651** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 46 transactions: 0 alerts. Full transaction list: `witness/small_business.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $49,999 | 1 | $116,668 | $0 | $0 | 0 | $185,186 | 30% |
| 2 | $49,999 | 1 | $116,668 | $0 | $0 | 0 | $185,186 | 30% |
| 3 | $66,665 | 2 | $155,555 | $0 | $0 | 0 | $246,912 | 30% |
| 4 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 5 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 6 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 7 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 8 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |
| 9 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 10 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 11 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 12 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 50,000 (365 days) | $895,651 | none |
| R02 | High-risk geography activity | month | HR total <= 100,000 (months 1-12) | $895,651 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR share of OUT <= 30% (months 1-12) | $1,829,619 | +$933,952 |
| R04 | Significant change in high-risk activity | month | HR total <= 50,000 (months 1-2); HR growth <= 100% over 3m mean (months 3-12) | $971,984 | +$76,318 |
| R05 | Rapid movement of funds (in and out) | month | OUT < 90% of IN (months 1-12) | $1,084,315 – $1,150,000 | +$188,649 – $254,349 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 200,000 (months 1-2, 8, 12); INTL count < 10 (months 3-7, 9-11) | $895,651 | none |
| R07 | Cash deposit activity | month | CASH total <= 50,000 (months 1-12) | $895,651 | none |
| R08 | Profile deviation in total outflows | month | OUT growth <= 200% over 3m mean (months 1-12) | $895,651 | none |
| R09 | Cash in, international wire out | month | CASH total <= 25,000 (months 1-12) | $895,651 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 200,000 (months 1-2); ELEC count < 40 (months 3-12) | $895,651 | none |
| R11 | Large single international wire | each txn | no single FW txn > 250,000 (365 days) | $895,651 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $895,651 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 30,000 (371 days) | $895,651 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 40,000 (287 days); HR count < 2 (84 days) | $895,651 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT < 80% of IN (84 days); OUT total <= 75,000 (287 days) | $895,651 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 100,000 (354 days); HR count < 5 (40 days) | $895,651 | none |
| R17 | Daily outbound spike | day | OUT count < 4 (22 days); OUT total <= 40,000 (343 days) | $895,651 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R03 | p 30% -> 27% | $822,752 | $72,885 |
| R05 | p 90% -> 81% | $822,751 | $72,885 |
| R04 | X 50,000 -> 45,000 | $878,985 | $16,651 |
| R04 | g 100% -> 90% | $892,318 | $3,318 |

27 of 31 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $150,000 (0.5x) | $510,985 – $756,238 |
| $300,000 (1x) | $895,651 |
| $600,000 (2x) | $1,563,610 |
| $1,200,000 (4x) | $1,829,619 |
| $2,400,000 (8x) | $1,829,619 |
| no envelope (rules only) | $1,829,619 |

## High net worth

**B = $3,687,026** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 48 slot days restriction. Engine replay of 65 transactions: 0 alerts. Full transaction list: `witness/high_net_worth.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $99,999 | 1 | $0 | $233,334 | $0 | 0 | $1,144,452 | 30% |
| 2 | $99,999 | 1 | $0 | $233,334 | $0 | 0 | $0 | 30% |
| 3 | $143,332 | 3 | $249,989 | $84,455 | $0 | 0 | $0 | 30% |
| 4 | $228,886 | 4 | $0 | $534,071 | $0 | 0 | $847,731 | 30% |
| 5 | $314,811 | 4 | $0 | $734,562 | $0 | 0 | $1,165,971 | 30% |
| 6 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 7 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 8 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 9 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 10 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 11 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |
| 12 | $400,000 | 4 | $0 | $933,337 | $0 | 0 | $1,481,486 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 100,000 (365 days) | $3,687,026 – $3,722,037 | up to +$35,011 |
| R02 | High-risk geography activity | month | HR total <= 250,000 (months 1-4); HR count < 5 (months 5-12) | $3,687,026 – $3,707,037 | up to +$20,011 |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR share of OUT <= 30% (months 1-12) | $3,687,026 | none |
| R04 | Significant change in high-risk activity | month | HR total <= 100,000 (months 1-2); HR growth <= 100% over 3m mean (months 3-12) | $4,532,498 – $4,619,500 | +$845,461 – $932,474 |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 500,000 (months 1-3); OUT < 90% of IN (months 4-12) | $3,687,026 | none |
| R06 | High-value / high-frequency international wires | month | INTL total <= 500,000 (months 1-12) | $3,687,026 | none |
| R07 | Cash deposit activity | month | CASH total <= 50,000 (months 1-12) | $3,687,026 | none |
| R08 | Profile deviation in total outflows | month | OUT total <= 600,000 (months 1-3); OUT growth <= 200% over 3m mean (months 4-12) | $3,687,026 | none |
| R09 | Cash in, international wire out | month | CASH total <= 25,000 (months 1-12) | $3,687,026 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC count < 30 (months 1, 4-12); ELEC total <= 500,000 (months 2-3) | $3,687,026 | none |
| R11 | Large single international wire | each txn | no single FW txn > 500,000 (365 days) | $3,687,026 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (371 days) | $3,687,026 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 20,000 (371 days) | $3,687,026 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 80,000 (119 days); HR count < 2 (252 days) | $3,687,026 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 250,000 (308 days); OUT < 80% of IN (63 days) | $3,687,026 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 250,000 (158 days); HR count < 5 (236 days) | $3,687,026 | none |
| R17 | Daily outbound spike | day | OUT total <= 150,000 (353 days); OUT count < 3 (12 days) | $3,687,026 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R02 | k 5 -> 4 | $2,972,216 | $714,804 |
| R16 | k 5 -> 4 | $2,972,216 – $3,387,037 | $299,989 – $714,821 |
| R01 | X 100,000 -> 90,000 | $3,407,026 | $279,989 |
| R05 | p 90% -> 81% | $3,438,518 | $248,489 |
| R03 | p 30% -> 27% | $3,438,518 | $248,489 |
| R04 | X 100,000 -> 90,000 | $3,601,100 | $85,915 |
| R04 | g 100% -> 90% | $3,633,474 | $53,542 |
| R17 | k 3 -> 2 | $2,034,304 – $3,687,037 | $0 – $1,652,733 |
| R14 | k 2 -> 1 | $3,126,999 – $3,687,037 | $0 – $560,038 |

22 of 31 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $750,000 (0.5x) | $2,165,818 |
| $1,500,000 (1x) | $3,687,026 |
| $3,000,000 (2x) | $3,687,026 |
| $6,000,000 (4x) | $3,687,026 |
| $12,000,000 (8x) | $3,687,026 |
| no envelope (rules only) | $3,687,026 |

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
- Run time: 50 minutes.
