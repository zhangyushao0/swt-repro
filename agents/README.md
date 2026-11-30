# Regression test agent runner

Run from the repository root with Python 3.9+ and Git. Configure `LLM_API_KEY`,
`LLM_BASE_URL` (API root, typically ending in `/v1`), and `LLM_MODEL` in `.env`.
Use a Chat Completions endpoint that returns token usage. The OpenAI adapter uses
`max_completion_tokens`, JSON mode, and `reasoning_effort=none`, omitting temperature.
Use the same model, rates, and budget flags for all conditions.

```bash
python -m agents.run B0 --input-rate "$INPUT_RATE" --output-rate "$OUTPUT_RATE"
python -m agents.run A1 --input-rate "$INPUT_RATE" --output-rate "$OUTPUT_RATE"
python harness/check_predictions.py results/predictions/B0_run1.jsonl --split m3
```

Set `INPUT_RATE` and `OUTPUT_RATE` to the provider's USD per million tokens for
the selected model. Defaults cap generation at 12 model calls and 6,000 total
completion tokens per issue. B0 uses one call by design. Prompt tokens are
measured and billed separately. Report actual tokens, estimated generation USD,
wall time, and calls. Wall time includes tool use after fetching the snapshot.

The runner defaults to the ten Milestone 3 tasks. Use --split dev or --split test
for the tracked 30-case development or 70-case held-out split. It
fetches each pinned buggy commit into a local Git cache and reads that tree.
B0 gets the issue and excerpts from tracked Python files explicitly named in it.
A1 can search and read the tree. Candidates are new Python test files beside
existing tests. Each run produces one prediction per issue and A1–A3 also save
trajectories. Use `--run 2` for a fresh generation run. Each prediction is saved as soon as
the case finishes. To continue an interrupted run, repeat its command with
`--resume` and the same settings. Transient model request errors are retried
twice. Exhausted retries produce an empty patch with a generation error.
API usage reflects responses received. A timeout can leave provider-side
usage unknown.

Summarize saved trajectories with:

```bash
python -m scoring.trajectories results/predictions/A1_run1.jsonl
```

A tested submission has a recorded execution of the exact submitted patch.
A repair is a revised patch that reaches a test-body pass or fail after an
earlier candidate hit an execution error, timeout, collection failure, or
patch failure. Import/setup errors refer to the exact submitted patch's
last execution. A loop counts an extra occurrence of the same successful
tool action and input. Repeated invalid actions with the same error are
reported separately. A1 has no execution tool, so execution and repair
metrics are inapplicable there.

A2 and A3 need the Linux/WSL2 Docker harness and its Python environment. Follow
the [harness setup guide](../docs/harness_guide.md#2-setup-once) before running:

```bash
PY=~/swt-bench/.venv/bin/python
"$PY" -m agents.run A2 --input-rate "$INPUT_RATE" --output-rate "$OUTPUT_RATE"
"$PY" -m agents.run A3 --input-rate "$INPUT_RATE" --output-rate "$OUTPUT_RATE" \
  --checker checker.integration:review
```

The A3 command illustrates the module name for Jayant's integration. Point
`--checker` at the actual callable when it lands. The callable receives
`instance_id`, `condition`, `repo`, `problem_statement`, `model_patch`,
`buggy_status`, `buggy_failure_kind`, and `buggy_log`. Return a dictionary
with Boolean `accept` and string `reason`. A3 submits only a candidate that
ran with a test-body failure and received approval on that run. Rewriting the
test clears the approval; rerunning the same test keeps it while it still
fails. With `--a3-submit-on-accept`, the approved candidate is submitted
immediately (the m3 A3 run 2 setting). If the checker returns
`prompt_tokens` and `completion_tokens`, the runner records them as
`meta.checker_prompt_tokens`, `meta.checker_completion_tokens` and
`meta.checker_cost_usd` (same rates), separate from the agent's own cost.
Include both in A3's total experimental cost.

For the hosted pilot, use a Groq key with
`LLM_BASE_URL=https://api.groq.com/openai/v1` and
`LLM_MODEL=openai/gpt-oss-120b`. The Groq connection requires curl and requests
JSON mode for B0. GPT-OSS 120B agent runs use a registered Groq function to
return the same local actions as structured arguments. Each request uses low
reasoning, up to 1,800 completion tokens, and up to two recent action exchanges
alongside the original issue. A1's `--a1-lookups 2` pilot caps exploratory
lookups at two and submits the first valid candidate. The pilot uses the provider's listed rates of `--input-rate 0.15`
and `--output-rate 0.60` per million tokens. Keep the key in `.env`.

For local Ollama with an installed model, use `LLM_BASE_URL=http://127.0.0.1:11434/v1`,
`LLM_API_KEY=ollama` (a placeholder), and set `LLM_MODEL` to the installed model tag.
For local inference, pass zero for both rates. The runner requests JSON mode on the
default local Ollama endpoint. The pilot used `qwen2.5:3b`.

## Evaluation decisions from milestone feedback

- Compare A2 and A3 against A1 on the same issues. Report percentage-point
  changes in reproduction and false-reproduction rates, uncertainty, and cost.
  The milestones hypothesize where improvements occur without prescribing a
  minimum percentage increase.
- Keep the raw fail-to-pass score. Review pre-fix import/setup errors and
  possible off-target tests for the secondary strict on-target rate. A test
  whose only pre-fix failure is importing an API introduced by the patch
  provides no evidence of exercising the reported behavior.
- Three evaluation reruns repeat the same generated patch on buggy and fixed
  code. They test flakiness. A fresh generation run creates a new candidate
  per case and measures variation in generation.
- If one fix resolves two reports, assess each test against its own issue.
  A test matching its assigned report counts for that report. A test for the
  other report can qualify mechanically as fail-to-pass and is excluded from
  the strict on-target rate.
- The checker sees the issue, candidate, and buggy execution evidence.
  Evaluate its false-reproduction predictions offline against the held-out
  fixed-code labels with precision, recall, F1, and AUROC when scores exist.
- Use the Milestone 2 two-stage funnel for primary reporting. Retain
  execution status in the taxonomy to measure where B0, A1, A2, and A3 lose
  tests. The experiment measures gains from search, execution feedback,
  and verification with a fixed model and no training.

Local agent contract tests:

```bash
python -m unittest discover -s tests -p test_agents.py
```

## Checker accounting in A3

Each checker trajectory entry includes accept, reason, score, source, findings,
prompt/completion tokens, and estimated call cost. Prediction metadata separates
generation_* and checker_* usage. Standard token and cost fields include both
components when cost_includes_checker is true. Older M3 predictions store agent
usage in standard fields and checker usage separately, so add checker_cost_usd
to their cost_usd for a combined estimate.

The generation completion cap counts agent output only. Checker rates default
to the agent rates. Set --checker-input-rate and --checker-output-rate when
CHECKER_LLM_MODEL selects a different model. The approval-preservation fix and
--a3-submit-on-accept behavior from main are supported. No rerun is required to
retain the historical M3 results.


## Final evaluation and stopping experiment

Run from the repository root. Keep one model and the same cap across conditions.
Use new run numbers so final outputs cannot overwrite the pilot.

```bash
python -m agents.run B0 --split test --run 10 --input-rate 0.15 --output-rate 0.60
python harness/check_predictions.py results/predictions/B0_run10.jsonl --split test
python -m agents.run A1 --split test --run 10 --a1-lookups 2 --input-rate 0.15 --output-rate 0.60
```

A2, A2stop, and A3 require the SWT-bench Python environment and Docker host.
Confirm environment readiness and report exclusions before launching those runs.
Generation keeps all split issues. Evaluation handles reported harness exclusions.

A2stop is the controlled stopping experiment. It uses the A2 tools and caps.
It blocks repeated identical searches, file windows, and executions of the same
patch. Invalid repeats consume model calls but do not repeat tool execution.
After the model writes a candidate, the prompt directs it to run the candidate.
With two model calls left, it submits the most recent tested failing candidate.
If the last unrun rewrite exhausts the budget, it can restore an earlier tested
failure. An explicit discard or generation error does not trigger restoration.
A failing candidate may still be a false reproduction. The held-out evaluator
must measure the effect.

First smoke-test and tune only on development cases outside m3. Select the
cases before looking at results and keep settings frozen for test.

```bash
PY=~/swt-bench/.venv/bin/python
"$PY" -m agents.run A2 --split dev --instance-id <dev-id> --run 10 --input-rate 0.15 --output-rate 0.60
"$PY" -m agents.run A2stop --split dev --instance-id <dev-id> --run 10 --input-rate 0.15 --output-rate 0.60
"$PY" -m agents.run A2 --split test --run 11 --input-rate 0.15 --output-rate 0.60
"$PY" -m agents.run A2stop --split test --run 11 --input-rate 0.15 --output-rate 0.60
```

Use --resume only with the original split, case selection, and settings.
An optional 20-call A2 run is a separate budget comparison. Report calls,
tokens, runtime, cost, reproduction, and false-reproduction rates. If stopping
is transferred to A3, test and report it as an additional condition. Current
A3 supports its established --a3-submit-on-accept flag and checker.

```bash
"$PY" -m agents.run A3 --split test --run 10 --checker checker.integration:review --a3-submit-on-accept --input-rate 0.15 --output-rate 0.60
python -m scoring.diagnose_a2 results/predictions/A2_run1.jsonl --out results/tables/A2_run1_diagnosis.csv
```

For the professor's first question, raw fail-to-pass remains the mechanical
metric. A strict audit should inspect each reported success against its
assigned issue, test assertion, and buggy trace, and record whether an
unrelated change could explain the transition. Report uncertain and
off-target cases separately. The checker and agent must never receive the fix.

Jayant should freeze checker code and thresholds on dev, then evaluate it once
on held-out examples with all tuned examples excluded. Pooling repeated
predictions of one issue does not create independent issues.

## OpenAI final-run configuration (November 30)

The final generation model is `gpt-6-luna` at `https://api.openai.com/v1`.
Store the OpenAI key only in the ignored `.env`. Standard token rates are
$0.10 input and $0.50 output per million tokens; our estimates conservatively
charge cached input at the full input rate. Source:
https://developers.openai.com/api/docs/models/gpt-6-luna

Use 12 calls and 6,000 total completion tokens per issue. Reasoning is disabled
consistently for every condition. These are a new model experiment, separate
from the GPT-OSS pilot. Generation does not establish reproduction until scored.

```bash
python -m agents.run B0 --run 21 --split test --max-steps 12 --completion-tokens 6000 --input-rate 0.10 --output-rate 0.50
python -m agents.run A1 --run 21 --split test --max-steps 12 --completion-tokens 6000 --input-rate 0.10 --output-rate 0.50
```

Add `--resume` only to the identical original command after interruption.
Run 20 and run 22 are development smoke tests; do not pool them with test results.
The partial Groq B0 run 10 is also a separate diagnostic, not a final comparison.

For A2/A2stop on the Docker host, replace B0 with the condition name above.
Before running A2stop on test, validate both policies on the preselected dev
cases listed in docs/final_agent_findings.md. A3 additionally needs a frozen
checker and its provider configuration. The current checker has a separate
HTTP client: do not assume it supports a new OpenAI model just because the
agent does. Coordinate its request-format compatibility with Jayant before A3.
