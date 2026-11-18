# Milestone 3 agent runner

Run from the repository root with Python 3.9+ and Git. Configure `LLM_API_KEY`,
`LLM_BASE_URL` (API root, typically ending in `/v1`), and `LLM_MODEL` in `.env`.
Use a Chat Completions endpoint that accepts `max_tokens` and `temperature` and
returns token usage. Use the same model, rates, and budget flags for all conditions.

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

The runner uses the ten tracked Milestone 3 functional regression tasks. It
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
