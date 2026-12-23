# Money mule: worst-case undetected exposure per customer

**Question:** How much can pass through one customer, in and out again inside the window, with no alert?

These are worst cases for a customer who knows every rule, not expected losses. Thresholds and limits are made up. Figures are proven maximums, each with a plan within $100 of it that raises no alert; a range means the two did not meet.

## Assumptions

| Assumption | Value |
|---|---|
| Window: money arrives and leaves within | 5 days, arrival day included |
| Accounts held by the customer | 3 |
| Most one sender pays in per episode | $2,500 (electronic credits) |
| Transfers between own accounts | allowed, and ignored by the rules |
| Account status | established |
| Funding | electronic and cash |
| Customer limits, Retail (any 30 days) | $30,000 in, $15,000 of it cash, 150 transactions |
| Customer limits, Small business (any 30 days) | $300,000 in, $100,000 of it cash, 600 transactions |
| Customer limits, High net worth (any 30 days) | $1,500,000 in, $50,000 of it cash, 200 transactions |

Change them in `typologies/mule.toml`, or try one with `python3 typology.py typologies/mule.toml --ask --set sender_limit=5000`.

## Results: one episode

*No rules* is what the assumptions alone allow. *All leaves*: the customer keeps nothing. *Some stays*: money may be left behind to avoid a rule, and only what leaves is counted.

| Segment | Leaves | No rules | Library rules | Reduction | Library and added rules | Reduction | The same, all per customer | Reduction |
|---|---|---|---|---|---|---|---|---|
| Retail | all | $30,000 | **$30,000** | 0% | **$10,000** | 67% | **$10,000** | 67% |
| Retail | some stays | $30,000 | **$30,000** | 0% | **$13,750** | 54% | **$11,250** | 62% |
| Small business | all | $300,000 | **$300,000** | 0% | **$75,000** | 75% | **$73,500** | 75% |
| Small business | some stays | $300,000 | **$300,000** | 0% | **$75,000** | 75% | **$73,500** | 75% |
| High net worth | all | $535,000 | **$532,500** | 0% | **$175,000** | 67% | **$145,000** | 73% |
| High net worth | some stays | $535,000 | **$532,500** | 0% | **$175,000** | 67% | **$145,000** | 73% |

## Rules in this typology

| Rule | Name | Scope | Source |
|---|---|---|---|
| R05 | Rapid movement of funds (in and out) | account | library.py |
| R07 | Cash deposit activity | account | library.py |
| R09 | Cash in, international wire out | account | library.py |
| R10 | Funnel account (many inbound credits) | account | library.py |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | account | library.py |
| R13 | Cash velocity (rolling 7 days) | account | library.py |
| R15 | Rapid movement of funds (rolling 7 days) | account | library.py |
| R17 | Daily outbound spike | account | library.py |
| M01 | Many senders (7 days) | customer | added for this typology |
| M02 | Dominant sender (7 days) | customer | added for this typology |
| M03 | Pass-through at a lower share (7 days) | customer | added for this typology |
| M04 | Pass-through on a new or dormant account (7 days) | customer | added for this typology; only new or dormant accounts |

## Per account or per customer

Library rules only. *Separate*: per-account rules, no transfers between accounts. *With own transfers*: per-account rules, but money can arrive in one account and leave from another. *Per customer*: every rule checks the total.

| Segment | Leaves | Accounts | Separate | With own transfers | Per customer |
|---|---|---|---|---|---|
| Retail | all | 1 | $10,000 | $10,000 | $10,000 |
| Retail | all | 2 | $20,000 | $30,000 | $10,000 |
| Retail | all | 3 | $30,000 | $30,000 | $10,000 |
| Retail | all | 6 | $30,000 | $30,000 | $10,000 |
| Retail | some stays | 1 | $24,000 | $24,000 | $24,000 |
| Retail | some stays | 2 | $26,000 | $30,000 | $24,000 |
| Retail | some stays | 3 | $30,000 | $30,000 | $24,000 |
| Retail | some stays | 6 | $30,000 | $30,000 | $24,000 |
| Small business | all | 1 | $75,000 | $75,000 | $75,000 |
| Small business | all | 2 | $150,000 | $300,000 | $75,000 |
| Small business | all | 3 | $225,000 | $300,000 | $75,000 |
| Small business | all | 6 | $300,000 | $300,000 | $75,000 |
| Small business | some stays | 1 | $240,000 | $240,000 | $240,000 |
| Small business | some stays | 2 | $255,000 | $300,000 | $240,000 |
| Small business | some stays | 3 | $270,000 | $300,000 | $240,000 |
| Small business | some stays | 6 | $300,000 | $300,000 | $240,000 |
| High net worth | all | 1 | $250,000 | $250,000 | $250,000 |
| High net worth | all | 2 | $500,000 | $525,000 | $250,000 |
| High net worth | all | 3 | $530,000 | $532,500 | $250,000 |
| High net worth | all | 6 | $530,000 | $532,500 | $250,000 |
| High net worth | some stays | 1 | $408,000 | $408,000 | $408,000 |
| High net worth | some stays | 2 | $500,000 | $525,000 | $408,000 |
| High net worth | some stays | 3 | $530,000 | $532,500 | $408,000 |
| High net worth | some stays | 6 | $530,000 | $532,500 | $408,000 |

## Which added rules put a ceiling on the exposure

Some stays. If the figure without a sender limit is much higher, the rule depends on that assumption.

| Rules | Retail, $2,500 per sender | Retail, no sender limit | Small business, $2,500 per sender | Small business, no sender limit | High net worth, $2,500 per sender | High net worth, no sender limit |
|---|---|---|---|---|---|---|
| Library rules only | $30,000 | $30,000 | $300,000 | $300,000 | $532,500 | $1,500,000 |
| + M01 | $27,500 | $30,000 | $87,500 | $300,000 | $175,000 | $1,500,000 |
| + M02 | $30,000 | $30,000 | $300,000 | $300,000 | $532,500 | $1,500,000 |
| + M03 | $15,000 | $15,000 | $150,000 | $150,000 | $266,250 | $750,000 |
| + M01 and M02 | $27,500 | $30,000 | $87,500 | $300,000 | $175,000 | $1,500,000 |
| All rules | $13,750 | $15,000 | $75,000 | $150,000 | $175,000 | $750,000 |

## Most one sender pays in

All rules.

| Segment | Leaves | $500 | $1,000 | $2,500 | $5,000 | $10,000 | no limit |
|---|---|---|---|---|---|---|---|
| Retail | all | $10,000 | $10,000 | $10,000 | $10,000 | $10,000 | $10,000 |
| Retail | some stays | $10,000 | $10,000 | $13,750 | $15,000 | $15,000 | $15,000 |
| Small business | all | $75,000 | $75,000 | $75,000 | $75,000 | $75,000 | $75,000 |
| Small business | some stays | $75,000 | $75,000 | $75,000 | $75,000 | $75,000 | $150,000 |
| High net worth | all | $147,000 | $175,000 | $175,000 | $175,000 | $175,000 | $250,000 |
| High net worth | some stays | $147,000 | $175,000 | $175,000 | $175,000 | $175,000 | $750,000 |

## Value of each rule

Some stays. *Added if removed*: how much more could move without the rule. *On its own*: the exposure if it were the only rule.

| Rule | Name | Retail: added if removed | Retail: on its own | Small business: added if removed | Small business: on its own | High net worth: added if removed | High net worth: on its own |
|---|---|---|---|---|---|---|---|
| R05 | Rapid movement of funds (in and out) | $0 | no effect | $0 | no effect | $0 | $532,500 |
| R07 | Cash deposit activity | $0 | no effect | $0 | no effect | $0 | no effect |
| R09 | Cash in, international wire out | $0 | no effect | $0 | no effect | $0 | no effect |
| R10 | Funnel account (many inbound credits) | $0 | no effect | $0 | no effect | $0 | no effect |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | $0 | no effect | $0 | no effect | $0 | no effect |
| R13 | Cash velocity (rolling 7 days) | $0 | no effect | $0 | no effect | $0 | no effect |
| R15 | Rapid movement of funds (rolling 7 days) | $0 | no effect | $0 | no effect | $0 | $532,500 |
| R17 | Daily outbound spike | $0 | no effect | $0 | no effect | $0 | no effect |
| M01 | Many senders (7 days) | +$1,250 | $27,500 | +$75,000 | $87,500 | +$91,250 | $175,000 |
| M02 | Dominant sender (7 days) | $0 | no effect | $0 | no effect | $0 | no effect |
| M03 | Pass-through at a lower share (7 days) | +$13,750 | $15,000 | +$12,500 | $150,000 | $0 | $266,250 |

## Account status

| Segment | Leaves | Established | New | Dormant |
|---|---|---|---|---|
| Retail | all | $10,000 | $3,000 | $3,000 |
| Retail | some stays | $13,750 | $13,750 | $13,750 |
| Small business | all | $75,000 | $20,000 | $20,000 |
| Small business | some stays | $75,000 | $43,750 | $43,750 |
| High net worth | all | $175,000 | $75,000 | $75,000 |
| High net worth | some stays | $175,000 | $87,500 | $87,500 |

## Limits of this analysis

- One customer and one episode. Likelihood, alert handling and other controls are not covered.
- Every sender is treated as a different person. One person behind several names defeats the sender rules.
- Cash has no sender, so the sender rules and the sender limit cover electronic credits only.
- Nothing else happens in the accounts, and the episode follows a quiet week.
- Payees are not tracked, so there is no first-time payee rule.
- Wires to and from high-risk countries are left out, with their rules.

Every plan is replayed through `engine.py`, with the limits and the money trail rechecked separately. Consistency checks: all pass.
