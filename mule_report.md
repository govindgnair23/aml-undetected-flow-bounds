# Money mule typology: worst-case undetected exposure

**Question:** how much can pass through one mule account, with every dollar out within 5 days of arriving, and no alert?

**How to read this.** These are worst cases for a customer who knows every rule and threshold. They are not expected losses, and say nothing about how likely such a customer is. Thresholds and customer limits are made up.

- **Inherent**: the most the assumed customer limits allow, with no rules.
- **Residual**: the most that passes with the rules on (R05, R07, R09, R10, R12, R13, R15, R17).
- **All leaves**: the mule keeps nothing.
- **Some stays**: money may be left behind to avoid a rule; only what leaves in the window is counted.

## One 5-day episode

| Segment | Inherent | Residual, all leaves | Reduction | Residual, some stays | Reduction |
|---|---|---|---|---|---|
| Retail | $30,000 | **$9,999** | 67% | **$23,999** | 20% |
| Small business | $300,000 | **$74,999** | 75% | **$239,999** | 20% |
| High net worth | $1,500,000 | **$249,999** | 83% | **$1,199,999** | 20% |

If the mule is funded by cash only:

| Segment | Inherent | Residual, all leaves | Reduction | Residual, some stays | Reduction |
|---|---|---|---|---|---|
| Retail | $15,000 | $9,999 | 33% | $9,999 | 33% |
| Small business | $50,000 | $36,000 | 28% | $36,000 | 28% |
| High net worth | $50,000 | $19,999 | 60% | $19,999 | 60% |

## Length of the window

| Segment | Leaves | 1 day | 3 days | 5 days |
|---|---|---|---|---|
| Retail | all | $9,999 | $9,999 | $9,999 |
| Retail | some stays | $23,999 | $23,999 | $23,999 |
| Small business | all | $74,999 | $74,999 | $74,999 |
| Small business | some stays | $239,999 | $239,999 | $239,999 |
| High net worth | all | $249,999 | $249,999 | $249,999 |
| High net worth | some stays | $1,199,999 | $1,199,999 | $1,199,999 |

## Repeated over 90 days

Inherent exposure is three times the 30-day inflow limit. Ranges are where the solver ran out of time.

| Segment | Leaves | Inherent | 1 day | 3 days | 5 days | Reduction (5 days) |
|---|---|---|---|---|---|---|
| Retail | all | $90,000 | $59,997 | $75,996 – $76,216 | $79,999 | 11% |
| Retail | some stays | $90,000 | $82,998 | $86,564 | $86,999 | 3% |
| Small business | all | $900,000 | $449,997 | $569,992 – $690,000 | $689,997 – $720,746 | 20% – 23% |
| Small business | some stays | $900,000 | $777,257 – $825,000 | $809,997 – $857,550 | $809,997 – $867,075 | 4% – 10% |
| High net worth | all | $4,500,000 | $1,499,997 | $2,041,993 – $2,750,000 | $2,041,993 – $2,863,724 | 36% – 55% |
| High net worth | some stays | $4,500,000 | $3,698,531 – $4,050,000 | $3,874,488 – $4,320,678 | $3,874,488 – $4,320,729 | 4% – 14% |

## Value of each rule

One 5-day episode. *Added if removed*: how much more could pass without the rule. *On its own*: the exposure if it were the only rule. A rule that adds $0 but works on its own is backed up by another rule.

### Retail

| Rule | Name | All leaves: added if removed | On its own | Some stays: added if removed | On its own | Cash only: added if removed | On its own |
|---|---|---|---|---|---|---|---|
| R05 | Rapid movement of funds (in and out) | $0 | no effect | $0 | no effect | $0 | no effect |
| R07 | Cash deposit activity | $0 | no effect | $0 | no effect | $0 | no effect |
| R09 | Cash in, international wire out | $0 | no effect | $0 | no effect | $0 | no effect |
| R10 | Funnel account (many inbound credits) | $0 | no effect | $0 | no effect | $0 | no effect |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | $0 | no effect | $0 | no effect | $0 | no effect |
| R13 | Cash velocity (rolling 7 days) | $0 | no effect | $0 | no effect | $0 | $10,000 |
| R15 | Rapid movement of funds (rolling 7 days) | +$20,000 | $9,999 | +$6,000 | $23,999 | $0 | $9,999 |
| R17 | Daily outbound spike | $0 | no effect | $0 | no effect | $0 | no effect |

### Small business

| Rule | Name | All leaves: added if removed | On its own | Some stays: added if removed | On its own | Cash only: added if removed | On its own |
|---|---|---|---|---|---|---|---|
| R05 | Rapid movement of funds (in and out) | $0 | no effect | $0 | no effect | $0 | no effect |
| R07 | Cash deposit activity | $0 | no effect | $0 | no effect | $0 | no effect |
| R09 | Cash in, international wire out | $0 | no effect | $0 | no effect | $0 | no effect |
| R10 | Funnel account (many inbound credits) | $0 | no effect | $0 | no effect | $0 | no effect |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | $0 | no effect | $0 | no effect | +$4,000 | no effect |
| R13 | Cash velocity (rolling 7 days) | $0 | no effect | $0 | no effect | +$14,000 | $40,000 |
| R15 | Rapid movement of funds (rolling 7 days) | +$225,000 | $74,999 | +$60,000 | $239,999 | $0 | no effect |
| R17 | Daily outbound spike | $0 | no effect | $0 | no effect | $0 | no effect |

### High net worth

| Rule | Name | All leaves: added if removed | On its own | Some stays: added if removed | On its own | Cash only: added if removed | On its own |
|---|---|---|---|---|---|---|---|
| R05 | Rapid movement of funds (in and out) | $0 | no effect | $0 | no effect | $0 | no effect |
| R07 | Cash deposit activity | $0 | no effect | $0 | no effect | $0 | no effect |
| R09 | Cash in, international wire out | $0 | no effect | $0 | no effect | $0 | no effect |
| R10 | Funnel account (many inbound credits) | $0 | no effect | $0 | no effect | $0 | no effect |
| R12 | Structuring: cash deposits just under the CTR threshold (rolling 7 days) | $0 | no effect | $0 | no effect | $0 | no effect |
| R13 | Cash velocity (rolling 7 days) | $0 | no effect | $0 | no effect | +$30,000 | $19,999 |
| R15 | Rapid movement of funds (rolling 7 days) | +$1,250,000 | $249,999 | +$300,000 | $1,199,999 | $0 | no effect |
| R17 | Daily outbound spike | $0 | no effect | $0 | no effect | $0 | no effect |

R05 is checked per calendar month, so an episode that straddles a month end can split its outflow between two months and avoid it. The rows allow for that.

## How much depends on the assumed customer limits

| Segment | Leaves | Limits as assumed | 2x | 4x | 10x |
|---|---|---|---|---|---|
| Retail | all | $9,999 | $9,999 | $9,999 | $9,999 |
| Retail | some stays | $23,999 | $47,999 | $95,999 | $239,999 |
| Small business | all | $74,999 | $74,999 | $74,999 | $74,999 |
| Small business | some stays | $239,999 | $479,999 | $959,999 | $2,399,999 |
| High net worth | all | $249,999 | $249,999 | $249,999 | $249,999 |
| High net worth | some stays | $1,199,999 | $2,399,999 | $4,799,999 | $11,999,999 |

Where the figure grows with the limits, the customer limits are holding it down, not the rules.

## New account with no history

| Segment | Leaves | Existing account | New account |
|---|---|---|---|
| Retail | all | $9,999 | $9,999 |
| Retail | some stays | $23,999 | $23,999 |
| Small business | all | $74,999 | $74,999 |
| Small business | some stays | $239,999 | $239,999 |
| High net worth | all | $249,999 | $249,999 |
| High net worth | some stays | $1,199,999 | $1,199,999 |

None of these rules looks at account age. The existing account has past activity but nothing else happening during the episode.

## Rules on long-run change

R08 and R21 compare a month with the previous three. They are not in the mule rule set. This is what the exposure would be with them added.

| Segment | Leaves | Mule rules only | Plus long-run rules | New account, plus long-run rules |
|---|---|---|---|---|
| Retail | all | $9,999 | $9,999 | $9,999 |
| Retail | some stays | $23,999 | $23,998 | $23,996 |
| Small business | all | $74,999 | $74,999 | $74,999 |
| Small business | some stays | $239,999 | $239,999 | $239,996 |
| High net worth | all | $249,999 | $249,999 | $249,999 |
| High net worth | some stays | $1,199,999 | $1,199,998 | $1,199,996 |

## Rules a mule programme would have that are missing here

| Rule | Catches | Data needed | Basis |
|---|---|---|---|
| New account | High pass-through in the first weeks after opening | Account opening date | Rapid receipt and forwarding by students: [NCA, Jan 2025](https://www.nationalcrimeagency.gov.uk/who-we-are/publications/738-sars-reporter-booklet-january-2025/file) |
| Dormant account | Sudden activity after a long quiet period | Date of last activity | Large withdrawals from a previously dormant account: [HKMA, May 2023](https://www.hkma.gov.hk/media/eng/doc/key-information/guidelines-and-circular/guideline/Guideline_on_AML-CFT_(for_SVFs)_eng_May%202023.pdf) |
| Number of senders | Many unrelated senders in a few days | Counterparty identifier | Several P2P payments from unrelated accounts, then rapid transfer out: [FinCEN, Sep 2025](https://www.fincen.gov/system/files/2025-09/FinCEN-Notice-FMS-508C.pdf) |
| First-time payee | Most of the money leaves to a payee never paid before | Payee history | Same FinCEN notice (onward payment to an unrelated account) |
| Several accounts, one customer | Accounts opened in quick succession, activity added up per customer | Customer-account link | Several current accounts opened in quick succession: [NCA, Dec 2018](https://www.nationalcrimeagency.gov.uk/who-we-are/publications/250-sars-reporter-booklet-december-2018-1/file) |
| Short-window pass-through | Share of money leaving within 1 to 5 days, at a threshold below R15's 80% | None: a new threshold on existing data | Suggested by the results above, not by a source |

Left out on purpose: rules on long-run change (see above), and rules on high-risk countries and single foreign wires. So wires to and from high-risk countries are not allowed in the model either.

## Does this measure residual risk?

Partly. It is evidence about one control (transaction monitoring) against one risk. It does not replace the residual risk rating.

- **EU.** AMLA's final guidelines on business-wide risk assessment (27 November 2026) define residual risk as the risk a firm "remains exposed" to after its policies, procedures, systems and controls, assessed risk by risk. That matches an exposure per typology. ([AMLA](https://www.amla.europa.eu/document/download/7d7a7071-aa17-4a5d-a726-108047df1a81_en?filename=Final+Report+-+Guidelines+under+10%284%29+AMLR.pdf))
- **EU supervisors** score residual risk from an inherent risk score and a control quality score, 1 to 4. Under that formula controls count for at most half, so the percentage reduction here cannot be used as that score. ([AMLA, December 2025](https://www.amla.europa.eu/document/download/c8782141-45bf-4ef9-9d66-33e2f90e607e_en))
- **US.** FinCEN's April 2026 proposal would require risk assessment processes. No residual risk definition or final rule was found. ([Federal Register](https://www.federalregister.gov/documents/2026/04/10/2026-07033/anti-money-laundering-and-countering-the-financing-of-terrorism-programs))

These points come from search extracts of the official documents; the full texts could not be opened from this environment. Check them before quoting.

**Not covered:** likelihood, how many mule accounts exist, alert handling, customer checks and fraud controls, and several accounts working together.

## Method and checks

- The window counts the arrival day. Every start day over 90 days is considered, including episodes that straddle a month end.
- Customer limits apply to any 30 days, stricter than the calendar-month limits in `report.md`; cash stays below $10,000 a day.
- Money is matched to outflows oldest first. Episodes are solved on real days, with the upper bound and the plan within $100.
- Every plan is replayed through `engine.py`, and its limits and holding time are rechecked separately.

Consistency checks: all pass.
