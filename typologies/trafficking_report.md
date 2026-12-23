# Human trafficking (sexual exploitation proceeds): worst-case undetected exposure per customer

**Question:** How much can pass through one customer each month, month after month, with no alert?

These are worst cases for a customer who knows every rule, not expected losses. Thresholds and limits are made up. Figures are proven maximums, each with a plan within $100 of it that raises no alert; a range means the two did not meet. All figures are per month.

## Assumptions

| Assumption | Value |
|---|---|
| Period | a 30-day month, with the same schedule every month |
| Accounts held by the customer | 2 |
| Most one sender pays in per month | $900 (electronic credits) |
| Transfers between own accounts | allowed, and ignored by the rules |
| Account status | established |
| Funding | electronic and cash |
| Largest single electronic payment | $300 |
| Most electronic payments in a day | 10 |
| Customer limits, Retail (any 30 days) | $30,000 in, $15,000 of it cash, 150 transactions |
| Customer limits, Small business (any 30 days) | $300,000 in, $100,000 of it cash, 600 transactions |

Change them in `typologies/trafficking.toml`, or try one with `python3 typology.py typologies/trafficking.toml --ask --set sender_limit=5000`.

## Results: one month

*No rules* is what the assumptions alone allow. *All leaves*: the customer keeps nothing. *Some stays*: money may be left behind to avoid a rule, and only what leaves is counted. *Money received*: everything that comes in, whether it leaves or not.

| Segment | Leaves | No rules | Library rules | Reduction | Library and added rules | Reduction | The same, all per customer | Reduction |
|---|---|---|---|---|---|---|---|---|
| Retail | money received | $30,000 | **$30,000** | 0% | **$22,800** | 24% | **$22,800** | 24% |
| Retail | some stays | $30,000 | **$30,000** | 0% | **$11,400** | 62% | **$11,400** | 62% |
| Retail | all | $30,000 | **$30,000** | 0% | **$6,000** | 80% | **$6,000** | 80% |
| Small business | money received | $190,000 | **$190,000** | 0% | **$35,000** | 82% | **$35,000** | 82% |
| Small business | some stays | $190,000 | **$190,000** | 0% | **$35,000** | 82% | **$35,000** | 82% |
| Small business | all | $190,000 | **$190,000** | 0% | **$35,000** | 82% | **$35,000** | 82% |

These hold once the pattern is running. Starting it from nothing can alert, because the rules then see a part-empty month. Rules that would catch the first month of the plans found:

- Retail, money received: T03
- Retail, some stays: T03, T05
- Retail, all: none
- Small business, money received: none
- Small business, some stays: none
- Small business, all: none

## Rules in this typology

| Rule | Name | Scope | Source | Published indicator |
|---|---|---|---|---|
| R05 | Rapid movement of funds (in and out) | account | library.py |  |
| R07 | Cash deposit activity | account | library.py |  |
| R10 | Funnel account (many inbound credits) | account | library.py |  |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | account | library.py |  |
| R13 | Cash velocity (rolling 7 days) | account | library.py |  |
| R15 | Rapid movement of funds (rolling 7 days) | account | library.py |  |
| R17 | Daily outbound spike | account | library.py |  |
| T01 | Many payers (30 days) | customer | added for this typology | Multiple P2P transfers from accounts with no previous relationship: [FinCEN, May 2026](https://www.fincen.gov/system/files/2026-05/FinCEN-WCHT-Notice.pdf) |
| T02 | Frequent electronic credits (7 days) | customer | added for this typology | Frequent P2P transfers from multiple accounts: same FinCEN notice |
| T03 | Mostly cash (30 days) | customer | added for this typology | Frequent cash deposits and no ACH payments; activity almost always in cash: [FinCEN, Oct 2020](https://www.fincen.gov/system/files/advisory/2020-10-15/Advisory%20Human%20Trafficking%20508%20FINAL_0.pdf) |
| T04 | Frequent cash deposits (30 days) | customer | added for this typology | Frequent cash deposits at ATMs, then quick transfers out: FinCEN, May 2026 |
| T05 | Deposits followed by payments out (30 days) | customer | added for this typology | Deposits followed rapidly by withdrawals, bill payments or transfers: [FINTRAC, Jul 2021](https://fintrac-canafe.canada.ca/intel/operation/oai-hts-2021-eng) |

## Per account or per customer

Library rules only. *Separate*: per-account rules, no transfers between accounts. *With own transfers*: per-account rules, but money can arrive in one account and leave from another. *Per customer*: every rule checks the total.

| Segment | Leaves | Accounts | Separate | With own transfers | Per customer |
|---|---|---|---|---|---|
| Retail | some stays | 1 | $27,000 | $27,000 | $27,000 |
| Retail | some stays | 2 | $30,000 | $30,000 | $27,000 |
| Retail | some stays | 4 | $30,000 | $30,000 | $27,000 |
| Retail | all | 1 | $20,000 | $20,000 | $20,000 |
| Retail | all | 2 | $30,000 | $30,000 | $20,000 |
| Retail | all | 4 | $30,000 | $30,000 | $20,000 |
| Small business | some stays | 1 | $160,200 | $160,200 | $160,200 |
| Small business | some stays | 2 | $190,000 | $190,000 | $160,200 |
| Small business | some stays | 4 | $190,000 | $190,000 | $160,200 |
| Small business | all | 1 | $150,000 | $150,000 | $150,000 |
| Small business | all | 2 | $190,000 | $190,000 | $150,000 |
| Small business | all | 4 | $190,000 | $190,000 | $150,000 |

## Which added rules put a ceiling on the exposure

Some stays. If the figure without a sender limit is much higher, the rule depends on that assumption.

| Rules | Retail, $900 per sender | Retail, no sender limit | Small business, $900 per sender | Small business, no sender limit |
|---|---|---|---|---|
| Library rules only | $30,000 | $30,000 | $190,000 | $190,000 |
| + T01 | $27,600 | $30,000 | $115,000 | $190,000 |
| + T02 | $26,400 | $26,400 | $132,143 | $132,143 |
| + T03 | $30,000 | $30,000 | $180,000 | $180,000 |
| + T04 | $30,000 | $30,000 | $140,000 | $140,000 |
| + T05 | $15,000 | $15,000 | $95,000 | $95,000 |
| All rules | $11,400 | $11,400 | $35,000 | $40,000 |

## Most one sender pays in

All rules.

| Segment | Leaves | $300 | $900 | $1,500 | no limit |
|---|---|---|---|---|---|
| Retail | money received | $8,400 | $22,800 | $22,800 | $22,800 |
| Retail | some stays | $6,000 | $11,400 | $11,400 | $11,400 |
| Retail | all | $6,000 | $6,000 | $6,000 | $6,000 |
| Small business | money received | $35,000 | $35,000 | $42,000 | $64,286 |
| Small business | some stays | $35,000 | $35,000 | $40,000 | $40,000 |
| Small business | all | $35,000 | $35,000 | $40,000 | $40,000 |

## Largest single electronic payment

All rules.

| Segment | Leaves | $100 | $200 | $300 | $500 |
|---|---|---|---|---|---|
| Retail | money received | $12,857 | $14,390 – $15,200 | $22,800 | $25,200 |
| Retail | some stays | $6,429 | $7,191 – $7,600 | $11,400 | $12,600 |
| Retail | all | $6,000 | $6,000 | $6,000 | $6,000 |
| Small business | money received | $35,000 | $35,000 | $35,000 | $35,000 |
| Small business | some stays | $35,000 | $35,000 | $35,000 | $35,000 |
| Small business | all | $35,000 | $35,000 | $35,000 | $35,000 |

## Most electronic payments in a day

All rules.

| Segment | Leaves | 3 | 5 | 10 | 20 |
|---|---|---|---|---|---|
| Retail | money received | $22,800 | $22,800 | $22,800 | $22,800 |
| Retail | some stays | $11,400 | $11,400 | $11,400 | $11,400 |
| Retail | all | $6,000 | $6,000 | $6,000 | $6,000 |
| Small business | money received | $35,000 | $35,000 | $35,000 | $35,000 |
| Small business | some stays | $35,000 | $35,000 | $35,000 | $35,000 |
| Small business | all | $35,000 | $35,000 | $35,000 | $35,000 |

## Value of each rule

Some stays. *Added if removed*: how much more could move without the rule. *On its own*: the exposure if it were the only rule.

| Rule | Name | Retail: added if removed | Retail: on its own | Small business: added if removed | Small business: on its own |
|---|---|---|---|---|---|
| R05 | Rapid movement of funds (in and out) | $0 | no effect | $0 | no effect |
| R07 | Cash deposit activity | $0 | no effect | $0 | no effect |
| R10 | Funnel account (many inbound credits) | $0 | no effect | $0 | no effect |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | $0 | no effect | $0 | no effect |
| R13 | Cash velocity (rolling 7 days) | $0 | no effect | $0 | no effect |
| R15 | Rapid movement of funds (rolling 7 days) | $0 | no effect | $0 | no effect |
| R17 | Daily outbound spike | $0 | no effect | $0 | no effect |
| T01 | Many payers (30 days) | $0 | $27,600 | +$5,000 | $115,000 |
| T02 | Frequent electronic credits (7 days) | +$1,200 | $26,400 | $0 | $132,143 |
| T03 | Mostly cash (30 days) | +$1,800 | no effect | +$5,000 | $180,000 |
| T04 | Frequent cash deposits (30 days) | $0 | no effect | $0 | $140,000 |
| T05 | Deposits followed by payments out (30 days) | +$11,400 | $15,000 | $0 | $95,000 |

## Indicators this model cannot use

| Indicator | Data needed | Basis |
|---|---|---|
| Time of day | Transaction time | ATM cash between 10pm and 5am: FinCEN, May 2026 |
| Travel, lodging and living costs | Merchant type on card payments | Unusual spending on hotels, transport and essentials: FinCEN, Oct 2020 and May 2026 |
| Payment memos | Memo text | Vague references disguising payment for commercial sex: FinCEN, May 2026 |
| Adverts and shared contact details | Phone, email and address, matched to external data | Identifiers shared with commercial sex advertisements: FinCEN, Oct 2020 |
| Linked customers | Links between customers | Consolidating funds received by others: FinCEN, May 2026 |
| Deposits in one area, withdrawals in another | Location of cash activity | Funnel accounts: FinCEN, Oct 2020 |

## Limits of this analysis

- One customer and one month. Likelihood, alert handling and other controls are not covered.
- Every sender is treated as a different person. One person behind several names defeats the sender rules.
- Cash has no sender, so the sender rules and the sender limit cover electronic credits only.
- Nothing else happens in the accounts. Genuine business in the same accounts could hide more.
- Every month has 30 days and the same schedule. Uneven months are not covered.
- Payees are not tracked, so there is no first-time payee rule.
- Wires to and from high-risk countries are left out, with their rules.

Every plan is replayed through `engine.py`, with the limits and the money trail rechecked separately. Consistency checks: all pass.
