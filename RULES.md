# Rule sign-off

Every bound in `report.md` assumes the model reads each rule the way the bank wrote it. Check each row: the source wording, the condition the model encodes (an alert fires only when every condition holds), when the rule runs, and the open points. A rule that is misread gives a bound for a different library.

Thresholds shown are the Retail segment's; the other segments use the same wording with the thresholds listed at the end.

## Rules (schedule: daily)

| Rule | Source wording | Model reading | Window | Runs | Days not monitored | To confirm | Signed off |
|---|---|---|---|---|---|---|---|
| R01 | Any outgoing wire to a high-risk jurisdiction above $10,000. | `some transaction t in HR with amount(t) > 10,000` | each transaction | daily | none | Compares each transaction, not the day's total. | [ ] |
| R02 | Wires to high-risk jurisdictions in a calendar month total more than $15,000 across 3 or more wires. | `sum(HR) > 15,000 AND count(HR) >= 3, over the calendar month` | calendar month | end of each month | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R03 | Wires to high-risk jurisdictions in a calendar month total more than $5,000 and exceed 25% of all outgoing payments that month. | `sum(HR) > 5,000 AND sum(HR) > 25% x sum(OUT), over the calendar month` | calendar month | end of each month | none | A month with no outgoing payments has share 0, so it cannot alert. | [ ] |
| R04 | Wires to high-risk jurisdictions in a calendar month total more than $10,000 and exceed the average of the previous 3 months by more than 100%. | `sum(HR) > 10,000 AND sum(HR) > 2.00 x mean of the previous 3 calendar months` | calendar month | end of each month | none | Previous months come from the customer's history before the year starts. | [ ] |
| R05 | Outgoing payments in a calendar month total more than $20,000 and amount to at least 90% of the funds received that month. | `sum(OUT) > 20,000 AND sum(OUT) >= 90% x sum(IN), over the calendar month` | calendar month | end of each month | none | Funds received and sent in the same window, in any order; no matching of dollars. | [ ] |
| R06 | International wires in a calendar month total more than $25,000 across 5 or more wires. | `sum(INTL) > 25,000 AND count(INTL) >= 5, over the calendar month` | calendar month | end of each month | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R07 | Cash deposits in a calendar month total more than $10,000 across 3 or more deposits. | `sum(CASH) > 10,000 AND count(CASH) >= 3, over the calendar month` | calendar month | end of each month | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R08 | Outgoing payments in a calendar month total more than $20,000 and exceed the average of the previous 3 months by more than 200%. | `sum(OUT) > 20,000 AND sum(OUT) > 3.00 x mean of the previous 3 calendar months` | calendar month | end of each month | none | Previous months come from the customer's history before the year starts. | [ ] |
| R09 | Cash deposits in a calendar month total more than $5,000 and international wires that month amount to at least 50% of them. | `sum(CASH) > 5,000 AND sum(INTL) >= 50% x sum(CASH), over the calendar month` | calendar month | end of each month | none | Funds received and sent in the same window, in any order; no matching of dollars. | [ ] |
| R10 | Incoming electronic credits in a calendar month total more than $20,000 across 15 or more credits. | `sum(ELEC) > 20,000 AND count(ELEC) >= 15, over the calendar month` | calendar month | end of each month | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R11 | Any outgoing wire to a foreign, not high-risk, jurisdiction above $50,000. | `some transaction t in FW with amount(t) > 50,000` | each transaction | daily | none | Compares each transaction, not the day's total. | [ ] |
| R12 | 3 or more cash deposits of $8,000 up to but not including $10,000 within 7 days. | `count(cash deposits in [8,000, 10,000)) >= 3, over the 7 days ending on each run day` | 7 days | daily | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R13 | Cash deposits over 7 days total more than $7,500 across 2 or more deposits. | `sum(CASH) > 7,500 AND count(CASH) >= 2, over the 7 days ending on each run day` | 7 days | daily | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R14 | Wires to high-risk jurisdictions over 7 days total more than $8,000 across 2 or more wires. | `sum(HR) > 8,000 AND count(HR) >= 2, over the 7 days ending on each run day` | 7 days | daily | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R15 | Outgoing payments over 7 days total more than $10,000 and amount to at least 80% of the funds received over the same 7 days. | `sum(OUT) > 10,000 AND sum(OUT) >= 80% x sum(IN), over the 7 days ending on each run day` | 7 days | daily | none | Funds received and sent in the same window, in any order; no matching of dollars. | [ ] |
| R16 | Wires to high-risk jurisdictions over 30 days total more than $15,000 across 3 or more wires. | `sum(HR) > 15,000 AND count(HR) >= 3, over the 30 days ending on each run day` | 30 days | daily | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R17 | Outgoing payments in one day total more than $5,000 across 2 or more payments. | `sum(OUT) > 5,000 AND count(OUT) >= 2, over the 1 day` | 1 day | daily | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R18 | Wires to high-risk jurisdictions in a calendar month total more than $5,000 and exceed the average of the previous 3 months by more than 3 standard deviations of those months. | `sum(HR) > 5,000 AND sum(HR) > mean + 3 x sample sd of the previous 3 calendar months` | calendar month | end of each month | none | Sample standard deviation (divide by n-1); 'previous 3 months' is recomputed every month (rolling), not a profile fixed in advance; sd 0 means any amount above X and the mean alerts. | [ ] |
| R19 | Any incoming wire from a high-risk jurisdiction above $10,000. | `some transaction t in HRIN with amount(t) > 10,000` | each transaction | daily | none | Compares each transaction, not the day's total. | [ ] |
| R20 | Wires from high-risk jurisdictions in a calendar month total more than $10,000 across 2 or more wires. | `sum(HRIN) > 10,000 AND count(HRIN) >= 2, over the calendar month` | calendar month | end of each month | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R21 | Funds received in a calendar month total more than $15,000 and exceed the average of the previous 3 months by more than 150%. | `sum(IN) > 15,000 AND sum(IN) > 2.50 x mean of the previous 3 calendar months` | calendar month | end of each month | none | Previous months come from the customer's history before the year starts. | [ ] |
| R22 | Wires from high-risk jurisdictions over 7 days total more than $5,000 across 2 or more wires. | `sum(HRIN) > 5,000 AND count(HRIN) >= 2, over the 7 days ending on each run day` | 7 days | daily | none | Counts transactions, not counterparties; 'more than' is strict, 'or more' is not. | [ ] |
| R23 | Wires from high-risk jurisdictions in a calendar month total more than $5,000 and exceed 25% of all funds received that month. | `sum(HRIN) > 5,000 AND sum(HRIN) > 25% x sum(IN), over the calendar month` | calendar month | end of each month | none | A month with no outgoing payments has share 0, so it cannot alert. | [ ] |

Throughout: amounts are compared in dollars and cents; a customer is a single account (linked accounts are out of scope); cash deposited in one day stays below the $10,000 currency transaction report limit when the segment's envelope says so; windows reaching back before 1 January use the customer's history.

## Run schedules compared

A rolling rule looks only at the days its runs cover. When the lookback is shorter than the time between runs, some days are never looked at, and activity on them is invisible to that rule. `report.md` gives B under each schedule.

| Schedule | Rule | Runs | Window | Days not monitored |
|---|---|---|---|---|
| daily | R12 | daily | 7 days | none |
| daily | R13 | daily | 7 days | none |
| daily | R14 | daily | 7 days | none |
| daily | R15 | daily | 7 days | none |
| daily | R16 | daily | 30 days | none |
| daily | R17 | daily | 1 day | none |
| daily | R22 | daily | 7 days | none |
| weekly | R12 | weekly, Sun | 7 days | none |
| weekly | R13 | weekly, Sun | 7 days | none |
| weekly | R14 | weekly, Sun | 7 days | none |
| weekly | R15 | weekly, Sun | 7 days | none |
| weekly | R16 | weekly, Sun | 30 days | none |
| weekly | R17 | daily | 1 day | none |
| weekly | R22 | weekly, Sun | 7 days | none |
| month-end | R12 | monthly, last day | 7 days | 281 days: 1-24 Jan, 1-21 Feb, 1-24 Mar, ... (12 gaps) |
| month-end | R13 | monthly, last day | 7 days | 281 days: 1-24 Jan, 1-21 Feb, 1-24 Mar, ... (12 gaps) |
| month-end | R14 | monthly, last day | 7 days | 281 days: 1-24 Jan, 1-21 Feb, 1-24 Mar, ... (12 gaps) |
| month-end | R15 | monthly, last day | 7 days | 281 days: 1-24 Jan, 1-21 Feb, 1-24 Mar, ... (12 gaps) |
| month-end | R16 | monthly, last day | 30 days | 7 days: 1 Jan, 1 Mar, 1 May, ... (7 gaps) |
| month-end | R17 | daily | 1 day | none |
| month-end | R22 | monthly, last day | 7 days | 281 days: 1-24 Jan, 1-21 Feb, 1-24 Mar, ... (12 gaps) |

## Thresholds by segment

| Rule | Retail | Small business | High net worth |
|---|---|---|---|
| R01 | `some transaction t in HR with amount(t) > 10,000` | `some transaction t in HR with amount(t) > 50,000` | `some transaction t in HR with amount(t) > 100,000` |
| R02 | `sum(HR) > 15,000 AND count(HR) >= 3, over the calendar month` | `sum(HR) > 100,000 AND count(HR) >= 5, over the calendar month` | `sum(HR) > 250,000 AND count(HR) >= 5, over the calendar month` |
| R03 | `sum(HR) > 5,000 AND sum(HR) > 25% x sum(OUT), over the calendar month` | `sum(HR) > 25,000 AND sum(HR) > 30% x sum(OUT), over the calendar month` | `sum(HR) > 50,000 AND sum(HR) > 30% x sum(OUT), over the calendar month` |
| R04 | `sum(HR) > 10,000 AND sum(HR) > 2.00 x mean of the previous 3 calendar months` | `sum(HR) > 50,000 AND sum(HR) > 2.00 x mean of the previous 3 calendar months` | `sum(HR) > 100,000 AND sum(HR) > 2.00 x mean of the previous 3 calendar months` |
| R05 | `sum(OUT) > 20,000 AND sum(OUT) >= 90% x sum(IN), over the calendar month` | `sum(OUT) > 150,000 AND sum(OUT) >= 90% x sum(IN), over the calendar month` | `sum(OUT) > 500,000 AND sum(OUT) >= 90% x sum(IN), over the calendar month` |
| R06 | `sum(INTL) > 25,000 AND count(INTL) >= 5, over the calendar month` | `sum(INTL) > 200,000 AND count(INTL) >= 10, over the calendar month` | `sum(INTL) > 500,000 AND count(INTL) >= 10, over the calendar month` |
| R07 | `sum(CASH) > 10,000 AND count(CASH) >= 3, over the calendar month` | `sum(CASH) > 50,000 AND count(CASH) >= 10, over the calendar month` | `sum(CASH) > 50,000 AND count(CASH) >= 5, over the calendar month` |
| R08 | `sum(OUT) > 20,000 AND sum(OUT) > 3.00 x mean of the previous 3 calendar months` | `sum(OUT) > 150,000 AND sum(OUT) > 3.00 x mean of the previous 3 calendar months` | `sum(OUT) > 600,000 AND sum(OUT) > 3.00 x mean of the previous 3 calendar months` |
| R09 | `sum(CASH) > 5,000 AND sum(INTL) >= 50% x sum(CASH), over the calendar month` | `sum(CASH) > 25,000 AND sum(INTL) >= 50% x sum(CASH), over the calendar month` | `sum(CASH) > 25,000 AND sum(INTL) >= 50% x sum(CASH), over the calendar month` |
| R10 | `sum(ELEC) > 20,000 AND count(ELEC) >= 15, over the calendar month` | `sum(ELEC) > 200,000 AND count(ELEC) >= 40, over the calendar month` | `sum(ELEC) > 500,000 AND count(ELEC) >= 30, over the calendar month` |
| R11 | `some transaction t in FW with amount(t) > 50,000` | `some transaction t in FW with amount(t) > 250,000` | `some transaction t in FW with amount(t) > 500,000` |
| R12 | `count(cash deposits in [8,000, 10,000)) >= 3, over the 7 days ending on each run day` | `count(cash deposits in [8,000, 10,000)) >= 3, over the 7 days ending on each run day` | `count(cash deposits in [8,000, 10,000)) >= 3, over the 7 days ending on each run day` |
| R13 | `sum(CASH) > 7,500 AND count(CASH) >= 2, over the 7 days ending on each run day` | `sum(CASH) > 30,000 AND count(CASH) >= 5, over the 7 days ending on each run day` | `sum(CASH) > 20,000 AND count(CASH) >= 2, over the 7 days ending on each run day` |
| R14 | `sum(HR) > 8,000 AND count(HR) >= 2, over the 7 days ending on each run day` | `sum(HR) > 40,000 AND count(HR) >= 2, over the 7 days ending on each run day` | `sum(HR) > 80,000 AND count(HR) >= 2, over the 7 days ending on each run day` |
| R15 | `sum(OUT) > 10,000 AND sum(OUT) >= 80% x sum(IN), over the 7 days ending on each run day` | `sum(OUT) > 75,000 AND sum(OUT) >= 80% x sum(IN), over the 7 days ending on each run day` | `sum(OUT) > 250,000 AND sum(OUT) >= 80% x sum(IN), over the 7 days ending on each run day` |
| R16 | `sum(HR) > 15,000 AND count(HR) >= 3, over the 30 days ending on each run day` | `sum(HR) > 100,000 AND count(HR) >= 5, over the 30 days ending on each run day` | `sum(HR) > 250,000 AND count(HR) >= 5, over the 30 days ending on each run day` |
| R17 | `sum(OUT) > 5,000 AND count(OUT) >= 2, over the 1 day` | `sum(OUT) > 40,000 AND count(OUT) >= 4, over the 1 day` | `sum(OUT) > 150,000 AND count(OUT) >= 3, over the 1 day` |
| R18 | `sum(HR) > 5,000 AND sum(HR) > mean + 3 x sample sd of the previous 3 calendar months` | `sum(HR) > 25,000 AND sum(HR) > mean + 3 x sample sd of the previous 3 calendar months` | `sum(HR) > 50,000 AND sum(HR) > mean + 3 x sample sd of the previous 3 calendar months` |
| R19 | `some transaction t in HRIN with amount(t) > 10,000` | `some transaction t in HRIN with amount(t) > 50,000` | `some transaction t in HRIN with amount(t) > 100,000` |
| R20 | `sum(HRIN) > 10,000 AND count(HRIN) >= 2, over the calendar month` | `sum(HRIN) > 50,000 AND count(HRIN) >= 4, over the calendar month` | `sum(HRIN) > 200,000 AND count(HRIN) >= 4, over the calendar month` |
| R21 | `sum(IN) > 15,000 AND sum(IN) > 2.50 x mean of the previous 3 calendar months` | `sum(IN) > 150,000 AND sum(IN) > 2.50 x mean of the previous 3 calendar months` | `sum(IN) > 750,000 AND sum(IN) > 2.50 x mean of the previous 3 calendar months` |
| R22 | `sum(HRIN) > 5,000 AND count(HRIN) >= 2, over the 7 days ending on each run day` | `sum(HRIN) > 25,000 AND count(HRIN) >= 2, over the 7 days ending on each run day` | `sum(HRIN) > 100,000 AND count(HRIN) >= 2, over the 7 days ending on each run day` |
| R23 | `sum(HRIN) > 5,000 AND sum(HRIN) > 25% x sum(IN), over the calendar month` | `sum(HRIN) > 25,000 AND sum(HRIN) > 30% x sum(IN), over the calendar month` | `sum(HRIN) > 100,000 AND sum(HRIN) > 30% x sum(IN), over the calendar month` |

