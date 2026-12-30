# aml-undetected-flow-bounds

Worst-case undetected flow under an AML rule library, as a prototype for the question: *over
12 months, how much can one customer in a segment send to high-risk jurisdictions without any
rule alerting?* The same machinery answers the other directions (total sent out, received,
deposited in cash, received from high-risk jurisdictions, passed through) and compares run schedules for the rolling rules.

See [`report.md`](report.md) for the results, and [`RULES.md`](RULES.md) for the rule sign-off
table. Each headline witness plan, as dated transactions, is in [`witness/`](witness).

| File | Role |
|---|---|
| `library.py` | Rule library (23 rules, outbound and inbound, as data, with their source wording), segment thresholds, envelopes, history, calendar, run schedules, questions |
| `model.py` | MILP models that bracket B: a relaxation for the upper bound, a restriction for the witness |
| `engine.py` | Independent rule engine that replays a witness transaction by transaction |
| `run.py` | Runs all segments, questions, schedules and sensitivity analyses, and writes `report.md` and `witness/` |
| `signoff.py` | Writes `RULES.md`: each rule's wording beside the model's reading, its schedule and the days it never looks at |
| `app.py`, `app/` | Local web app: choose a typology, edit its assumptions, pick scenarios from its library, see the maximum, a pattern that achieves it, and which scenarios matter |
| `scenarios.py` | Scenarios as structured data: checks one, and says it in plain English |
| `agent.py` | Turns a rule described in words into one of those scenarios, with any language model (built on the open-source Pydantic AI) |
| `eval_agent.py` | Scores a language model on 18 rule descriptions, including ones it should ask about or refuse |
| `typology.py` | One optimiser for any typology. Reads a file of explicit assumptions and rules (`typologies/mule.toml`): accounts, limit per sender, episode length, rules per account or per customer. So far: money mules (`mule.toml`, one episode of a few days) and human trafficking, sexual exploitation proceeds (`trafficking.toml`, a pattern repeated every month). Results in `typologies/mule_report.md` and `typologies/trafficking_report.md`; for a quick answer, `python3 typology.py typologies/mule.toml --ask --set sender_limit=5000` |
| `mule.py` | First mule version, one account and no senders, but also covers 90 days: the most that can pass through one account within X days, unalerted. Writes `mule_report.md`; try `--window 7` or `--rules R05,R15` |
| `lean/` | Lean pilot: machine-checked soundness and tightness for a toy library (see `lean/README.md`) |

```bash
pip install -r requirements.txt
```

To use the app, then open http://127.0.0.1:8765 (it listens on your computer only):

```bash
python3 app.py
```

To test it:

```bash
python3 test_app.py
```

### Describing scenarios in words

Optional. It needs extra packages and a language model of your choice, named `provider:model`:

```bash
pip install -r requirements-agent.txt
```

```bash
python3 app.py --model provider:model
```

| Model from | `--model` | Also set |
|---|---|---|
| OpenAI | `openai:<model>` | `OPENAI_API_KEY` |
| Anthropic | `anthropic:<model>` | `ANTHROPIC_API_KEY` |
| Google | `google:<model>` | `GOOGLE_API_KEY` |
| Your own computer, through Ollama | `ollama:<model>` | nothing |
| Any service with an OpenAI-compatible API | `openai-chat:<model>` | `OPENAI_BASE_URL`, and `OPENAI_API_KEY` (any text if it needs none) |

Other providers Pydantic AI supports work too; install their extra, for example `pydantic-ai-slim[mistral]`.
If a model cannot call tools, set `AML_OUTPUT=prompted`. If it is slow, raise `AML_SECONDS` (default 120).

The model only proposes. Code checks the proposal and sends mistakes back to it, the app shows the result as a plain
sentence, and a check that uses no model lists every number you did not say and every number you said that was not
used. Nothing is added until you confirm. It also compares money in
with money out. It cannot catch every misreading, so read the sentence. Your description, your answers and the typology's name are sent to the model's provider;
limits, assumptions and results are not. Scenarios you add are kept in your browser.

Choose a capable model. A small open one (Qwen2.5 7B, compressed to 4 bits, `AML_OUTPUT=prompted`) got 7 of the 18
test descriptions right; its other answers were mostly needless questions, and four were wrong scenarios. Hosted
models have not been scored yet. Before relying on a model, score it (this uses your key):

```bash
AML_MODEL=provider:model python3 eval_agent.py
```

To test the agent's code without a model:

```bash
python3 test_agent.py
```

To rebuild the published tables:

```bash
python3 signoff.py
```

```bash
python3 run.py
```

A full run takes about 2 hours on 4 cores. `python3 run.py --schedules-only` reruns just the
weekly and month-end cases and updates that section. `--inflow-only` does the
same for the no-envelope inflow table (about a minute). `python3 run.py --skip-sensitivity` skips the
per-rule sensitivity analyses, and `AML_TIME_SCALE=0.1` shortens every solve for a smoke test.

## Rules, windows and the envelope

A rule alerts when **all** its conditions hold, so it is evaded by keeping **any one** false.
Rules run over a calendar month, a single day, or a rolling window of W days. A rolling rule
has a run schedule (`runs` in `library.py`): daily, weekly on a given weekday, or monthly on a
given day. Each run looks at the W days ending on the run day. When the lookback is shorter
than the time between runs, some days are never looked at; `RULES.md` lists them. Runs early
in the next year still see the last days of this year, so year-end activity is not free.

| Type | Alerts when |
|---|---|
| `single_txn` | any single transaction in the group is above X |
| `amount_count` | total > X and count ≥ k (X = 0 means any amount) |
| `amount_share` | total > X and share of another group > p |
| `amount_growth` | total > X and total > (1+g) × mean of the prior months (monthly only) |
| `amount_zscore` | total > X and total > mean + z × sample sd of a 3-month baseline: the previous 3 months (rolling) or the 3 months before the year (fixed) (monthly only) |
| `flow_through` | total > X and outflow ≥ p × inflow |

Channels: wires out to high-risk jurisdictions (`HR`), other foreign wires out (`FW`),
domestic payments out (`DOM`), cash deposits (`CASHB`, `CASHL`), other incoming credits
(`ELEC`) and wires in from high-risk jurisdictions (`HRIN`). Inbound rules R19-R23 watch
`HRIN` and total inflow; R21 (growth in total inflow) is the only rule that limits how much
can come in overall.

Cash deposits between $8,000 and $10,000 form their own group (`CASHB`), which the
structuring rule counts. The engine classifies each deposit by its amount.

The **envelope** is a set of assumptions about what a plausible customer in the segment can do:
monthly inflow, cash, transaction counts, and keeping each day's cash below the currency
transaction report threshold. Without it, padding with clean flow can make many libraries
unbounded, so the report gives B both with and without it.

## Questions

The objective is a parameter (`objective=` in `model.bounds`, listed in `library.OBJECTIVES`):

| Objective | Maximises, over 12 months with no alert |
|---|---|
| `HR` | wires to high-risk jurisdictions (the headline) |
| `OUT` | total sent out |
| `IN` | total received |
| `CASH` | total cash deposited |
| `HRIN` | wires received from high-risk jurisdictions |
| `THRU` | the smaller of total in and total out (equal to `OUT` when the account starts empty) |

## How B is computed

The exact problem, a 365-day grid with every rolling window checked on every run day, is too hard
to solve directly. Both HiGHS and CP-SAT were tried, and neither found good plans or useful
bounds in minutes. So B is bracketed instead:

- **Upper bound, from a relaxation.** The same rules on 12 monthly periods or about 63
  week-and-month blocks. Each rolling window is checked only on the whole periods inside it, and
  amounts are real numbers. Removing constraints can only raise the optimum, so it is a proven
  upper bound.
- **Lower bound, from a restriction.** Transactions are allowed only on evenly spaced slot
  days, every real window is still checked, and amounts stay $1 clear of each threshold. The
  plan is replayed through `engine.py`, and a plan that raises any alert is discarded.

A rolling standard-deviation baseline is not linear in the plan. With 3 baseline months the
deviations from their mean lie in a plane, so the sd is bracketed by measuring their length
along 24 directions: the witness uses a measurement that never exceeds the true sd, and the
relaxation one that never falls below it (dividing by cos 7.5°). Both stay MILPs.

With no envelope, the growth rule on total inflow (R21) still limits each month to the larger of X
and 2.5 times the average of the previous three. Those limits are computed exactly and used as the
inflow caps; the most that can be received in total is simply their sum.

When the two meet, B is known. This split also suits the Lean plan: the relaxation is the
soundness side, and the witness is the tightness side.

To add a rule, add a dict in `library.py`. A new rule *type* needs an encoding in `model.py`
and an evaluator in `engine.py`. Keeping those two implementations separate is deliberate:
the engine is the check on the encoding.

## Limits

Single customer only. The thresholds are illustrative, not any vendor's defaults. The
calendar is one non-leap year.
