# Undetected flow to high-risk jurisdictions: prototype results

Question: over 12 months, how much can one customer in a segment send to high-risk jurisdictions without any rule in the library alerting?

The library has 17 rules: 11 evaluated per calendar month and 6 daily or rolling-window rules (structuring, cash velocity, high-risk wire velocity, rapid movement and high-risk activity over rolling 7 and 30 days, and a daily outbound spike). Thresholds, envelopes and histories are illustrative (see `library.py`).

Each figure is bracketed: the **upper bound** is proven by a relaxed model, the **lower bound** is a concrete plan replayed transaction by transaction through the independent rule engine (`engine.py`) with no alert. One number means the two meet (to within $100, the safety margins kept below each threshold).

## Summary

| Segment | B: all 17 rules | B: 11 monthly rules only | B: rules only, no envelope | Witness alerts | Monthly inflow assumed |
|---|---|---|---|---|---|
| Retail | **$79,010** | $79,010 | $185,865 – $195,875 | 0 | $30,000 |
| Small business | **$895,651** | $895,651 | $1,829,619 | 0 | $300,000 |
| High net worth | **$3,687,026** | $3,687,026 | $3,687,026 | 0 | $1,500,000 |

## Retail

**B = $79,010** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 36 transactions: 0 alerts. Full transaction list: `witness/retail.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $4,999 | 1 | $15,000 | $0 | $0 | 0 | $19,999 | 25% |
| 2 | $6,524 | 1 | $19,575 | $0 | $0 | 0 | $29,000 | 25% |
| 3 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 4 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 5 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 6 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 7 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |
| 8 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 9 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 10 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 11 | $6,749 | 1 | $20,250 | $0 | $0 | 0 | $30,000 | 25% |
| 12 | $6,749 | 1 | $0 | $20,250 | $0 | 0 | $30,000 | 25% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 10,000 (365 days) | $79,010 | none |
| R02 | High-risk geography activity | month | HR total <= 15,000 (months 1-12) | $79,010 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR total <= 5,000 (months 1); HR share of OUT <= 25% (months 2-12) | $213,329 | +$134,304 |
| R04 | Significant change in high-risk activity | month | HR total <= 10,000 (months 1-12) | $79,010 | none |
| R05 | Rapid movement of funds (in and out) | month | OUT total <= 20,000 (months 1); OUT < 90% of IN (months 2-12) | $91,399 – $111,912 | +$12,374 – $32,902 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 25,000 (months 1, 7, 12); INTL count < 5 (months 2-6, 8-11) | $79,010 | none |
| R07 | Cash deposit activity | month | CASH total <= 10,000 (months 1-12) | $79,010 | none |
| R08 | Profile deviation in total outflows | month | OUT total <= 20,000 (months 1); OUT growth <= 200% over 3m mean (months 2-12) | $79,235 – $81,000 | +$210 – $1,990 |
| R09 | Cash in, international wire out | month | CASH total <= 5,000 (months 1-12) | $79,010 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 20,000 (months 1); ELEC count < 15 (months 2-12) | $79,010 | none |
| R11 | Large single international wire | each txn | no single FW txn > 50,000 (365 days) | $79,010 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (365 days) | $79,010 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 7,500 (365 days) | $79,010 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 8,000 (365 days) | $79,010 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT < 80% of IN (84 days); OUT total <= 10,000 (281 days) | $79,010 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 15,000 (365 days) | $79,010 | none |
| R17 | Daily outbound spike | day | OUT count < 2 (23 days); OUT total <= 5,000 (342 days) | $79,010 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R03 | p 25% -> 22% | $70,533 – $71,622 | $7,388 – $8,492 |
| R05 | p 90% -> 81% | $71,810 | $7,185 |
| R08 | X 20,000 -> 18,000 | $76,760 – $78,525 | $485 – $2,265 |
| R08 | g 200% -> 180% | $77,245 – $78,590 | $420 – $1,780 |
| R17 | k 2 -> 1 | $59,988 – $79,025 | $0 – $19,037 |
| R04 | g 100% -> 90% | $73,986 – $79,025 | $0 – $5,039 |
| R09 | p 50% -> 45% | $73,986 – $79,025 | $0 – $5,039 |
| R17 | X 5,000 -> 4,500 | $75,511 – $79,025 | $0 – $3,514 |
| R02 | k 3 -> 2 | $75,736 – $79,025 | $0 – $3,289 |
| R06 | k 5 -> 4 | $75,736 – $79,025 | $0 – $3,289 |
| R13 | X 7,500 -> 6,750 | $75,736 – $79,025 | $0 – $3,289 |
| R13 | k 2 -> 1 | $75,736 – $79,025 | $0 – $3,289 |
| R14 | X 8,000 -> 7,200 | $75,736 – $79,025 | $0 – $3,289 |
| R15 | X 10,000 -> 9,000 | $75,736 – $79,025 | $0 – $3,289 |
| R16 | X 15,000 -> 13,500 | $75,736 – $79,025 | $0 – $3,289 |
| R06 | X 25,000 -> 22,500 | $76,460 – $79,025 | $0 – $2,565 |
| R03 | X 5,000 -> 4,500 | $76,985 – $79,025 | $0 – $2,040 |
| R14 | k 2 -> 1 | $77,260 – $79,025 | $0 – $1,765 |
| R09 | X 5,000 -> 4,500 | $77,402 – $79,025 | $0 – $1,623 |
| R07 | k 3 -> 2 | $77,485 – $79,025 | $0 – $1,540 |
| R02 | X 15,000 -> 13,500 | $77,486 – $79,025 | $0 – $1,540 |
| R04 | X 10,000 -> 9,000 | $77,486 – $79,025 | $0 – $1,540 |
| R05 | X 20,000 -> 18,000 | $77,486 – $79,025 | $0 – $1,540 |

8 of 31 single-threshold changes provably leave B unchanged. A range starting at $0 means the shorter sensitivity solves could not settle whether that change matters.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $15,000 (0.5x) | $59,988 |
| $30,000 (1x) | $79,010 |
| $60,000 (2x) | $143,010 |
| $120,000 (4x) | $192,212 – $195,875 |
| $240,000 (8x) | $189,201 – $195,875 |
| no envelope (rules only) | $185,865 – $195,875 |

## Small business

**B = $895,651** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 36 slot days restriction. Engine replay of 46 transactions: 0 alerts. Full transaction list: `witness/small_business.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $49,999 | 1 | $0 | $116,668 | $0 | 0 | $185,186 | 30% |
| 2 | $49,999 | 1 | $116,668 | $0 | $0 | 0 | $185,186 | 30% |
| 3 | $66,665 | 2 | $155,555 | $0 | $0 | 0 | $246,912 | 30% |
| 4 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |
| 5 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 6 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 7 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |
| 8 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |
| 9 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |
| 10 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |
| 11 | $80,999 | 2 | $0 | $189,000 | $0 | 0 | $300,000 | 30% |
| 12 | $80,999 | 2 | $189,000 | $0 | $0 | 0 | $300,000 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false (months for monthly rules, number of days for daily and rolling rules). Value of rule: how much B rises if the rule is removed.

| Rule | Name | Window | Escape route | B without rule | Value of rule |
|---|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | each txn | no single HR txn > 50,000 (365 days) | $895,651 | none |
| R02 | High-risk geography activity | month | HR total <= 100,000 (months 1-12) | $895,651 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | month | HR share of OUT <= 30% (months 1-12) | $1,829,619 | +$933,952 |
| R04 | Significant change in high-risk activity | month | HR total <= 50,000 (months 1-2); HR growth <= 100% over 3m mean (months 3-12) | $971,984 | +$76,318 |
| R05 | Rapid movement of funds (in and out) | month | OUT < 90% of IN (months 1-12) | $1,060,430 – $1,150,000 | +$164,763 – $254,349 |
| R06 | High-value / high-frequency international wires | month | INTL total <= 200,000 (months 1-2, 4, 8-11); INTL count < 10 (months 3, 5-7, 12) | $895,651 | none |
| R07 | Cash deposit activity | month | CASH total <= 50,000 (months 1-12) | $895,651 | none |
| R08 | Profile deviation in total outflows | month | OUT growth <= 200% over 3m mean (months 1-12) | $895,651 | none |
| R09 | Cash in, international wire out | month | CASH total <= 25,000 (months 1-12) | $895,651 | none |
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 200,000 (months 1-2); ELEC count < 40 (months 3-12) | $895,651 | none |
| R11 | Large single international wire | each txn | no single FW txn > 250,000 (365 days) | $895,651 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (365 days) | $895,651 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 30,000 (365 days) | $895,651 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 40,000 (288 days); HR count < 2 (77 days) | $895,651 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT < 80% of IN (84 days); OUT total <= 75,000 (281 days) | $895,651 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 100,000 (345 days); HR count < 5 (20 days) | $895,651 | none |
| R17 | Daily outbound spike | day | OUT count < 4 (19 days); OUT total <= 40,000 (346 days) | $895,651 | none |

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
| $150,000 (0.5x) | $470,985 – $738,650 |
| $300,000 (1x) | $895,651 |
| $600,000 (2x) | $1,563,610 |
| $1,200,000 (4x) | $1,829,619 |
| $2,400,000 (8x) | $1,829,619 |
| no envelope (rules only) | $1,829,619 |

## High net worth

**B = $3,687,026** over 12 months with no alert. Upper bound from the month grid relaxation; plan from the 48 slot days restriction. Engine replay of 64 transactions: 0 alerts. Full transaction list: `witness/high_net_worth.csv`.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Band deposits | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|---|
| 1 | $99,999 | 1 | $233,334 | $0 | $0 | 0 | $333,333 | 30% |
| 2 | $99,999 | 1 | $0 | $233,334 | $0 | 0 | $811,119 | 30% |
| 3 | $143,332 | 2 | $0 | $334,444 | $0 | 0 | $0 | 30% |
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
| R10 | Funnel account (many inbound credits) | month | ELEC total <= 500,000 (months 1, 3); ELEC count < 30 (months 2, 4-12) | $3,687,026 | none |
| R11 | Large single international wire | each txn | no single FW txn > 500,000 (365 days) | $3,687,026 | none |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | 7 days | no band deposits (365 days) | $3,687,026 | none |
| R13 | Cash velocity (rolling 7 days) | 7 days | CASH total <= 20,000 (365 days) | $3,687,026 | none |
| R14 | High-risk wire velocity (rolling 7 days) | 7 days | HR total <= 80,000 (113 days); HR count < 2 (252 days) | $3,687,026 | none |
| R15 | Rapid movement of funds (rolling 7 days) | 7 days | OUT total <= 250,000 (295 days); OUT < 80% of IN (70 days) | $3,687,026 | none |
| R16 | High-risk geography activity (rolling 30 days) | 30 days | HR total <= 250,000 (129 days); HR count < 5 (236 days) | $3,687,026 | none |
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
| R17 | k 3 -> 2 | $1,972,893 – $3,687,037 | $0 – $1,714,144 |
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

- **Exact problem.** One calendar year on a grid of 365 days. Monthly rules are evaluated on calendar months, rolling rules on every window ending on every day (windows reaching back before 1 January use the history in `library.py`). Cash deposited in a day stays below $10,000, since a currency transaction report aggregates a business day's cash. Single customer only; linked accounts are out of scope.
- **Upper bound (relaxation).** The same model on 12 monthly periods, or on ~63 week-and-month blocks, where rolling rules are checked only on windows made of whole periods and amounts are real numbers. It only drops constraints, so its optimum (proven by HiGHS) is at least B.
- **Lower bound (restriction).** Transactions are allowed only on evenly spaced slot days (36 to 52 per year), with every real window still checked, and amounts kept $1 clear of every threshold. The best plan is replayed through the engine; one that raised any alert would be discarded.
- **Solvers.** MILP via PuLP and HiGHS, with one binary per rule-period choosing which condition stays false. Solving the 365-day model directly failed with both HiGHS and CP-SAT: neither found good plans nor useful bounds in minutes, which is why B is bracketed instead.
- Headline results: 120s per solve. Sensitivity cases: 45s per solve with fewer slot patterns, so their ranges are wider.
- The adversary may split amounts freely, so a per-transaction threshold X over n transactions is evaded when the day's total is at most X times n.
- Run time: 37 minutes.
