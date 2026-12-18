# Undetected flow to high-risk jurisdictions: prototype results

Question: over 12 months, how much can one customer in a segment send to high-risk jurisdictions without any rule in the library alerting?

Thresholds, envelopes and histories are illustrative (see `library.py`). Every witness below was replayed as individual transactions through the independent rule engine (`engine.py`).

## Summary

| Segment | B: rules + envelope | Second solver (CBC) | B: rules only | Witness alerts in engine | Monthly inflow assumed |
|---|---|---|---|---|---|
| Retail | **$79,010** | agrees | $195,868 | 0 | $30,000 |
| Small business | **$895,650** | agrees | $1,829,615 | 0 | $300,000 |
| High net worth | **$3,687,022** | agrees | $3,687,023 | 0 | $1,500,000 |

## Retail

**B = $79,010** over 12 months with no alert. Least cover needed: $348,994 of inflows. Engine replay of 39 transactions: 0 alerts.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|
| 1 | $4,999 | 1 | $14,998 | $0 | $0 | $19,997 | 25% |
| 2 | $6,523 | 1 | $0 | $19,573 | $0 | $28,997 | 25% |
| 3 | $6,749 | 2 | $0 | $20,250 | $0 | $30,000 | 25% |
| 4 | $6,749 | 1 | $0 | $20,250 | $0 | $30,000 | 25% |
| 5 | $6,749 | 1 | $20,250 | $0 | $0 | $30,000 | 25% |
| 6 | $6,749 | 1 | $0 | $20,250 | $0 | $30,000 | 25% |
| 7 | $6,749 | 1 | $20,250 | $0 | $0 | $30,000 | 25% |
| 8 | $6,749 | 1 | $0 | $20,250 | $0 | $30,000 | 25% |
| 9 | $6,749 | 1 | $0 | $20,250 | $0 | $30,000 | 25% |
| 10 | $6,749 | 1 | $20,250 | $0 | $0 | $30,000 | 25% |
| 11 | $6,749 | 1 | $0 | $20,250 | $15,000 | $15,000 | 25% |
| 12 | $6,749 | 1 | $20,250 | $0 | $0 | $30,000 | 25% |

### Rule by rule

Escape route: the condition the witness keeps false, and in which months. Value of rule: how much B rises if the rule is removed.

| Rule | Name | Escape route (months) | B without rule | Value of rule |
|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | no single HR txn > 10,000 (1-12) | $79,010 | none |
| R02 | High-risk geography activity | HR total <= 15,000 (1-12) | $79,010 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | HR total <= 5,000 (1); HR share of OUT <= 25% (2-12) | $213,329 | +$134,319 |
| R04 | Significant change in high-risk activity | HR total <= 10,000 (1-12) | $79,010 | none |
| R05 | Rapid movement of funds (in and out) | OUT total <= 20,000 (1); OUT < 90% of IN (2-12) | $111,899 | +$32,890 |
| R06 | High-value / high-frequency international wires | INTL total <= 25,000 (1-4, 6, 8-9, 11); INTL count < 5 (5, 7, 10, 12) | $79,010 | none |
| R07 | Cash deposit activity | CASH total <= 10,000 (1-10, 12); CASH count < 3 (11) | $79,010 | none |
| R08 | Profile deviation in total outflows | OUT total <= 20,000 (1); OUT growth <= 200% over 3m mean (2-12) | $80,985 | +$1,976 |
| R09 | Cash in, international wire out | CASH total <= 5,000 (1-10, 12); INTL < 50% of CASH (11) | $79,010 | none |
| R10 | Funnel account (many inbound credits) | ELEC total <= 20,000 (1, 11); ELEC count < 15 (2-10, 12) | $79,010 | none |
| R11 | Large single international wire | no single FW txn > 50,000 (1-12) | $79,010 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R03 | p 25% -> 22% | $71,608 | $7,402 (9.4%) |
| R05 | p 90% -> 81% | $71,810 | $7,199 (9.1%) |
| R08 | X 20,000 -> 18,000 | $78,510 | $500 (0.6%) |
| R08 | g 200% -> 180% | $78,575 | $434 (0.5%) |

16 of 20 single-threshold changes leave B unchanged.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $15,000 (0.5x) | $59,988 |
| $30,000 (1x) | $79,010 |
| $60,000 (2x) | $143,010 |
| $120,000 (4x) | $195,868 |
| $240,000 (8x) | $195,868 |
| no envelope (rules only) | $195,868 |

## Small business

**B = $895,650** over 12 months with no alert. Least cover needed: $3,317,280 of inflows. Engine replay of 46 transactions: 0 alerts.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|
| 1 | $49,999 | 1 | $116,668 | $0 | $0 | $185,186 | 30% |
| 2 | $49,999 | 1 | $0 | $116,668 | $0 | $185,186 | 30% |
| 3 | $66,664 | 2 | $155,553 | $0 | $0 | $246,910 | 30% |
| 4 | $80,999 | 2 | $189,000 | $0 | $0 | $300,000 | 30% |
| 5 | $80,999 | 2 | $189,000 | $0 | $0 | $300,000 | 30% |
| 6 | $80,999 | 2 | $0 | $189,000 | $0 | $300,000 | 30% |
| 7 | $80,998 | 2 | $188,999 | $0 | $0 | $299,998 | 30% |
| 8 | $80,999 | 2 | $189,000 | $0 | $0 | $300,000 | 30% |
| 9 | $80,999 | 2 | $189,000 | $0 | $0 | $300,000 | 30% |
| 10 | $80,999 | 2 | $189,000 | $0 | $0 | $300,000 | 30% |
| 11 | $80,999 | 2 | $189,000 | $0 | $0 | $300,000 | 30% |
| 12 | $80,999 | 2 | $189,000 | $0 | $0 | $300,000 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false, and in which months. Value of rule: how much B rises if the rule is removed.

| Rule | Name | Escape route (months) | B without rule | Value of rule |
|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | no single HR txn > 50,000 (1-12) | $895,651 | none |
| R02 | High-risk geography activity | HR total <= 100,000 (1-12) | $895,651 | none |
| R03 | Concentration of outflows to high-risk jurisdictions | HR share of OUT <= 30% (1-12) | $1,829,615 | +$933,965 |
| R04 | Significant change in high-risk activity | HR total <= 50,000 (1-2); HR growth <= 100% over 3m mean (3-12) | $971,984 | +$76,334 |
| R05 | Rapid movement of funds (in and out) | OUT < 90% of IN (1-12) | $1,149,989 | +$254,339 |
| R06 | High-value / high-frequency international wires | INTL total <= 200,000 (1-2, 6); INTL count < 10 (3-5, 7-12) | $895,651 | none |
| R07 | Cash deposit activity | CASH total <= 50,000 (1-12) | $895,651 | none |
| R08 | Profile deviation in total outflows | OUT growth <= 200% over 3m mean (1-12) | $895,651 | none |
| R09 | Cash in, international wire out | CASH total <= 25,000 (1-12) | $895,651 | none |
| R10 | Funnel account (many inbound credits) | ELEC total <= 200,000 (1-2); ELEC count < 40 (3-12) | $895,651 | none |
| R11 | Large single international wire | no single FW txn > 250,000 (1-12) | $895,651 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R05 | p 90% -> 81% | $822,751 | $72,900 (8.1%) |
| R03 | p 30% -> 27% | $822,751 | $72,899 (8.1%) |
| R04 | X 50,000 -> 45,000 | $878,983 | $16,667 (1.9%) |
| R04 | g 100% -> 90% | $892,317 | $3,333 (0.4%) |

16 of 20 single-threshold changes leave B unchanged.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $150,000 (0.5x) | $539,984 |
| $300,000 (1x) | $895,650 |
| $600,000 (2x) | $1,563,606 |
| $1,200,000 (4x) | $1,829,615 |
| $2,400,000 (8x) | $1,829,615 |
| no envelope (rules only) | $1,829,615 |

## High net worth

**B = $3,687,022** over 12 months with no alert. Least cover needed: $13,528,532 of inflows. Engine replay of 61 transactions: 0 alerts.

### Witness (month by month)

| Month | To HR | HR wires | Other foreign | Domestic out | Cash in | Electronic in | HR share of out |
|---|---|---|---|---|---|---|---|
| 1 | $99,999 | 1 | $233,334 | $0 | $0 | $1,144,440 | 30% |
| 2 | $99,999 | 1 | $233,334 | $0 | $0 | $0 | 30% |
| 3 | $143,331 | 2 | $334,442 | $0 | $0 | $0 | 30% |
| 4 | $228,885 | 3 | $0 | $534,068 | $0 | $847,727 | 30% |
| 5 | $314,809 | 4 | $0 | $734,558 | $0 | $1,165,964 | 30% |
| 6 | $399,999 | 4 | $0 | $933,335 | $0 | $1,481,484 | 30% |
| 7 | $400,000 | 4 | $0 | $933,337 | $0 | $1,481,486 | 30% |
| 8 | $400,000 | 4 | $0 | $933,337 | $0 | $1,481,486 | 30% |
| 9 | $400,000 | 4 | $0 | $933,337 | $0 | $1,481,486 | 30% |
| 10 | $400,000 | 4 | $0 | $933,337 | $0 | $1,481,486 | 30% |
| 11 | $400,000 | 4 | $0 | $933,337 | $0 | $1,481,486 | 30% |
| 12 | $400,000 | 4 | $0 | $933,337 | $0 | $1,481,486 | 30% |

### Rule by rule

Escape route: the condition the witness keeps false, and in which months. Value of rule: how much B rises if the rule is removed.

| Rule | Name | Escape route (months) | B without rule | Value of rule |
|---|---|---|---|---|
| R01 | Large single wire to high-risk jurisdiction | no single HR txn > 100,000 (1-12) | $3,722,014 | +$34,992 |
| R02 | High-risk geography activity | HR total <= 250,000 (1-4); HR count < 5 (5-12) | $3,722,014 | +$34,992 |
| R03 | Concentration of outflows to high-risk jurisdictions | HR share of OUT <= 30% (1-12) | $3,687,023 | none |
| R04 | Significant change in high-risk activity | HR total <= 100,000 (1-2); HR growth <= 100% over 3m mean (3-12) | $4,619,497 | +$932,474 |
| R05 | Rapid movement of funds (in and out) | OUT total <= 500,000 (1-3); OUT < 90% of IN (4-12) | $3,687,023 | none |
| R06 | High-value / high-frequency international wires | INTL total <= 500,000 (1-12) | $3,687,023 | none |
| R07 | Cash deposit activity | CASH total <= 50,000 (1-12) | $3,687,023 | none |
| R08 | Profile deviation in total outflows | OUT total <= 600,000 (1-3); OUT growth <= 200% over 3m mean (4-12) | $3,687,023 | none |
| R09 | Cash in, international wire out | CASH total <= 25,000 (1-12) | $3,687,023 | none |
| R10 | Funnel account (many inbound credits) | ELEC count < 30 (1, 4-12); ELEC total <= 500,000 (2-3) | $3,687,023 | none |
| R11 | Large single international wire | no single FW txn > 500,000 (1-12) | $3,687,023 | none |

### Tightening one threshold by 10%

| Rule | Change | B after | Reduction |
|---|---|---|---|
| R02 | k 5 -> 4 | $2,972,214 | $714,808 (19.4%) |
| R01 | X 100,000 -> 90,000 | $3,407,023 | $280,000 (7.6%) |
| R05 | p 90% -> 81% | $3,438,514 | $248,508 (6.7%) |
| R03 | p 30% -> 27% | $3,438,514 | $248,508 (6.7%) |
| R04 | X 100,000 -> 90,000 | $3,601,097 | $85,925 (2.3%) |
| R04 | g 100% -> 90% | $3,633,471 | $53,551 (1.5%) |

14 of 20 single-threshold changes leave B unchanged.

### Envelope sweep (monthly inflow and cash available to the customer)

| Inflow cap per month | B |
|---|---|
| $750,000 (0.5x) | $2,165,817 |
| $1,500,000 (1x) | $3,687,022 |
| $3,000,000 (2x) | $3,687,023 |
| $6,000,000 (4x) | $3,687,023 |
| $12,000,000 (8x) | $3,687,023 |
| no envelope (rules only) | $3,687,023 |

## Consistency checks

Removing a rule or loosening the envelope can only raise B, and tightening a threshold can only lower it. Any solve that breaks this is listed here.

All checks pass.

Solves that hit the time limit (value is the best found, so a lower bound on the true B):

- Small business: sweep 0.5

## Method and limits

- MILP (PuLP + HiGHS). One binary per rule-month chooses which condition stays false; big-M values come from variable bounds. Passes: maximise B, then minimise inflow holding B, then fix integers and re-solve the LP. Each headline B is re-solved with a second MILP solver (CBC). Optimality gap 0.01%, 60s limit per pass.
- "Rules only" re-solves with a $10M and a $20M monthly inflow cap; B is reported finite only if it is the same at both.
- Monthly granularity: rules are evaluated on calendar months, so daily or rolling-window rules are not yet modelled. Single customer only; linked accounts are out of scope.
- The adversary may split amounts freely, so a per-transaction threshold X over n transactions is evaded when the total is at most X times n.
- Amounts stay $1 below each threshold so that rounding to cents cannot trip a rule; B is tight to within a few dollars.
- Run time: 245s.
