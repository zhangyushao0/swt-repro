# Prediction format (agents -> harness)

Agreed at the team meeting on 2026-11-06. Practical how-to (where tests must go, how to make
the diff, self-check): [docs/harness_guide.md](../docs/harness_guide.md).

One JSONL file per condition and run, for example `results/predictions/B0_run1.jsonl`.
One line per issue:

```json
{
  "instance_id": "django__django-11099",
  "model_name_or_path": "B0",
  "model_patch": "diff --git a/tests/test_repro.py b/tests/test_repro.py\n...",
  "meta": {
    "llm": "deepseek-chat",
    "prompt_tokens": 5123,
    "completion_tokens": 812,
    "cost_usd": 0.0021,
    "wall_time_s": 14.2,
    "steps": 1,
    "trajectory_path": "results/trajectories/B0_run1/django__django-11099.json"
  }
}
```

- `instance_id`: SWT-bench instance id.
- `model_name_or_path`: condition name (B0, A1, A2, A3).
- `model_patch`: unified diff that only adds or edits test files. An empty string means the
  agent gave up; it is scored as "no test".
- `meta`: cost and trajectory info for the cost and trajectory tables. B0 has `steps = 1` and
  no trajectory.

The first three fields follow the SWT-bench / SWE-bench prediction format, so the
official harness can read the same file. Check this when the harness is wired up.

## Trajectory file (A1-A3)

A JSON list of steps:

```json
[
  {"step": 1, "action": "search", "input": "...", "output": "..."},
  {"step": 2, "action": "run_test", "input": "<test patch>", "output": "<log>", "status": "error"}
]
```

`action` is one of `search`, `view_file`, `write_test`, `run_test`, `checker`, `submit`.
The trajectory metrics (ran its test before submitting, fixed the error after a failed run,
etc.) are computed from this file.
