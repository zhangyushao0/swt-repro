# Final generation and evaluation handoff

Branch: feat/final-agent-stopping. Final generation uses OpenAI gpt-6-luna,
reasoning_effort=none, JSON actions, 12 calls and 6,000 total completion tokens
per issue, standard rates 0.10 / 0.50 USD per million input / output tokens.
The key stays local. Every teammate uses their own authorized key.

## Zunyu: score the final candidates

After the files contain all 70 unique IDs and pass validation:

```bash
PY=~/swt-bench/.venv/bin/python
$PY harness/check_predictions.py results/predictions/B0_run21.jsonl --split test
$PY harness/check_predictions.py results/predictions/A1_run21.jsonl --split test
$PY -m harness.run_eval --predictions results/predictions/B0_run21.jsonl --condition B0 --run 21 --split test --reps 3
$PY -m harness.run_eval --predictions results/predictions/A1_run21.jsonl --condition A1 --run 21 --split test --reps 3
$PY -m scoring.score B0_run21 A1_run21 --split test --out results/tables/final_B0_vs_A1.md
$PY -m harness.export_checker_data B0_run21 --tracebacks
$PY -m harness.export_checker_data A1_run21 --tracebacks
```

Confirm environment readiness and disclose exclusions before scoring. Retain
all 70 generation IDs; distinguish infrastructure exclusions from agent failure.
Do not edit candidates after seeing fixed-code results. Keep fail-to-pass labels
and a separate issue-alignment audit for the professor's first question.

## Docker host: execution and stopping comparison

First validate both A2 and A2stop on the same three preselected development IDs:

```bash
$PY -m agents.run A2 --run 20 --split dev --instance-id django__django-14608 --instance-id matplotlib__matplotlib-23314 --instance-id sympy__sympy-13031 --max-steps 12 --completion-tokens 6000 --input-rate 0.10 --output-rate 0.50
$PY -m agents.run A2stop --run 20 --split dev --instance-id django__django-14608 --instance-id matplotlib__matplotlib-23314 --instance-id sympy__sympy-13031 --max-steps 12 --completion-tokens 6000 --input-rate 0.10 --output-rate 0.50
```

Use traceback-enabled execution consistently. Freeze the policy after development
validation, then generate A2_run21 and A2stop_run21 by replacing the dev selection
above with --split test. Add --resume to an interrupted identical command.
Both conditions must retain the same caps; increased budgets are a separate ablation.
The stopping policy is implemented and unit-tested, but its reproduction effect
is unmeasured until these runs are generated and scored.

## Jayant: checker freeze and held-out evaluation

Confirm the frozen commit, rules, threshold, prompt and model before test scoring.
The separate checker HTTP client currently needs an OpenAI-compatible request
configuration if it inherits gpt-6-luna: max_completion_tokens, no temperature,
reasoning_effort=none and JSON output. Validate that adapter on development
examples without changing the decision policy using test labels.

Evaluate the frozen checker on non-A3 test outputs. Exclude every issue used
in tuning and report precision, recall and coverage, plus issue-level dependence
when pooling conditions. The old 19/22 development catch rate is not held-out
performance. Keep model changes explicit; do not silently substitute a new judge.

Only then run A3_run21 on test with the same agent budgets and
--checker checker.integration:review --a3-submit-on-accept, recording the final
checker settings and rates. A3 does not currently inherit A2stop; keep this
comparison explicit instead of claiming it does.

## Krinal: artifacts and report

- Existing pilot diagnosis: results/tables/A2_run1_diagnosis.csv.
- Final report draft: docs/final_agent_findings.md.
- Experiment history: docs/experiment_log.md.
- Generation metrics: python -m scoring.generation_summary <prediction files> --out results/tables/final_generation.json.
- Trajectory metrics: python -m scoring.trajectories <prediction file>.
- Generate the final cost-per-confirmed-reproduction table only after scoring.
  Zero reproductions means undefined cost per reproduction, not zero cost.
- Save one successful and one failed trajectory for the recorded demo.

Generation summaries report candidates and costs, not reproduction. Before
submission, ensure predictions, trajectories, scored outcomes and exact settings
are committed, and the final report distinguishes completed work from gaps.
