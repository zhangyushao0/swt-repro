# Checker interface (checker -> A3, evaluation)

Follows the A3 contract in [agents/README.md](../agents/README.md); extra fields
are additive.

## Call

```python
from checker.integration import review
out = review(case)                    # A3: --checker checker.integration:review
```

`case` may contain only these input fields (anything else, such as `label_*`, is dropped
before the checker looks at it):

`instance_id`, `condition`, `run`, `repo`, `problem_statement`, `model_patch`,
`buggy_status`, `buggy_failure_kind`, `buggy_log`

These are the fields A3 passes and the input fields of `results/checker_data/<name>.jsonl`.
The checker never sees the developer fix, the fixed-code run, or `hints_text`.

## Return value

```json
{
  "accept": true,
  "reason": "The assertion checks the nested CompoundModel case from the issue. (rules: ...)",
  "score": 0.21,
  "source": "llm",
  "findings": ["test uses names from the issue: CompoundModel, separability_matrix"],
  "prompt_tokens": 1830,
  "completion_tokens": 95
}
```

| field | meaning |
|---|---|
| `accept` | `true` = looks like a true reproduction. A3 submits only accepted tests. |
| `reason` | short explanation, recorded in the A3 trajectory |
| `score` | estimated probability of a **false** reproduction, 0-1; `accept = score < threshold` (0.5). Used for AUROC. |
| `source` | `rules`, `llm`, or `rules_fallback` (LLM call failed) |
| `findings` | rule-based observations |
| `prompt_tokens`, `completion_tokens` | judge usage; 0 when the LLM was not called. Add to A3's cost. |

## How it decides

1. **Rules** (`checker/rules.py`), free and deterministic. Hard rejections, no LLM call:
   the test does not fail, it errors before running (syntax, import, collection, setup,
   timeout), it has an assertion that always fails, it dies on a bug in the test itself
   (`NameError`, fixture not found), or the framework says the test is set up wrongly (Django's
   "Database queries ... not allowed in SimpleTestCase"). Soft signals adjust the score: shares
   no code names with the issue, raises an exception type the issue mentions, calls an API that
   does not exist yet, crashes inside an installed third-party package, crashes in `setUp`.
2. **LLM judge** (`checker/judge.py`) for everything else: issue + test + buggy log ->
   `reproduces` / `false_reproduction` with a confidence. Final score = 0.7 judge + 0.3 rules.

## Frozen configuration (final study)

Frozen on 2026-12-01, before the checker saw any test-split data. All held-out numbers and
final A3 runs use this configuration; record it with every A3 run.

| item | value |
|---|---|
| decision code | commit `8b950fc` (`checker/rules.py`, `checker/judge.py` prompt, `checker/integration.py`) |
| threshold | 0.5 (`accept = score < 0.5`) |
| score | hard rules alone, else 0.7 judge + 0.3 rules |
| judge model | `openai/gpt-oss-120b` on Groq, temperature 0, `reasoning_effort` low, JSON mode, 1500 max tokens |
| judge prompt | `SYSTEM` in `checker/judge.py`, sha256 prefix `e34aa35dffd3` |
| truncation | issue 6000 chars, test 6000, buggy log tail 5000 |
| rates | USD 0.15 / 0.60 per M prompt / completion tokens |

Later changes to the evaluation script and to retry waits do not change any verdict.
Tuned on: the m3 instances (no overlap with the test split).

## Configuration (`.env`)

| variable | default |
|---|---|
| `CHECKER_MODE` | `llm` if an LLM is configured, else `rules` |
| `CHECKER_LLM_MODEL`, `CHECKER_LLM_BASE_URL`, `CHECKER_LLM_API_KEY` | fall back to the agents' `LLM_*` |
| `CHECKER_THRESHOLD` | `0.5` |

## Offline evaluation

```bash
python -m checker.evaluate results/checker_data/B0_run5.jsonl --mode rules
python -m checker.evaluate results/checker_data/*.jsonl --mode llm --out results/tables/checker_m3.md
```

Positive class = false reproduction (`label_fails and not label_reproduces`), among tests
that fail on buggy code. Reports precision, recall, F1, AUROC and the share of accepted tests
that truly reproduce, for all failing tests and for the test-body failures A3 sees. Flaky
cases are dropped by default. Tune weights and threshold on dev only.
