# Evaluation result format (harness -> scoring, checker)

Agreed at the team meeting on 2026-11-06. See also [docs/harness_guide.md](../docs/harness_guide.md).

Written by `harness/run_eval.py`:

- `results/eval/<condition>_run<run>/<instance_id>.json`: one file per instance
- `results/eval/<condition>_run<run>/summary.jsonl`: the same records, one per line
- `results/logs/<condition>_run<run>/rep<k>/<instance_id>/{buggy,fixed}.txt`: raw test logs

```json
{
  "instance_id": "django__django-11099",
  "condition": "B0",
  "run": 1,
  "patch_empty": false,
  "buggy": [
    {"status": "fail", "failure_kind": "assertion",
     "tests": {"test_ascii_validator (auth_tests.test_validators.UsernameValidatorsTests)": "FAILED"},
     "log_path": "results/logs/B0_run1/rep1/django__django-11099/buggy.txt"}
  ],
  "fixed": [
    {"status": "pass", "failure_kind": null, "tests": {"...": "PASSED"}, "log_path": "..."}
  ],
  "official": [
    {"resolved": true, "added_f2p": 1, "patch_applied": true, "report_found": true}
  ],
  "harness_error": false,
  "patch_applied": true,
  "fails": true,
  "reproduces": true,
  "flaky": false
}
```

`buggy`, `fixed` and `official` have one entry per rep (3 by default).

## Per-run status

| status | meaning |
|---|---|
| `pass` | every model test passed |
| `fail` | a model test ran and failed (assertion or exception inside the test) |
| `error` | the tests could not run properly: syntax, import, collection or setup error |
| `timeout` | the test command timed out |
| `no_tests` | the patch applied but none of its tests were run |
| `not_applied` | the test patch did not apply to the repository |
| `harness_error` | Docker or the harness failed; not the model's fault (reported and excluded) |

The instance-level `harness_error` flag is also set when a SWT-bench report or the base run
(same test files without the model patch) is missing, because the verdict is then unreliable.

"Model tests" are tests that are new in the model's patch, or whose status differs from
running the same test files without the patch. This ignores existing tests in a file the
model edited.

`failure_kind` is a first guess from the log text: `syntax`, `import`, `collection`,
`setup`, `assertion`, `exception`, `timeout`. It is the starting point for the manual
taxonomy (a)-(e), not the taxonomy itself.

## Instance-level outcomes

- `fails`: the buggy status is `fail`, `error` or `timeout` in **every** rep. This is the
  naive signal a developer sees before a fix exists.
- `reproduces`: the official SWT-bench success criterion holds in **every** rep: the patch
  adds at least one fail-to-pass test (fails on buggy code, passes with the developer fix)
  and does not add tests that fail after the fix.
- `flaky`: the reps disagree on the buggy status, the fixed status, or `resolved`.
- False reproduction: `fails and not reproduces`.

## What the checker may see

The fix-free checker (and A3) may only use: the issue text, the test code, and the
**buggy** logs. `fixed`, `official` and `reproduces` are labels for scoring and must never
be passed to the checker or the agent.

## Buggy-only execution tool (used by A2/A3)

```python
from harness.exec_tool import run_test
out = run_test(instance_id, test_patch, timeout=300)
# out: status, failure_kind, tests, log (truncated), duration_s, log_path
```

Runs once on buggy code only, with the same image and test command as the evaluation's
buggy run. The developer fix is never applied. The tool changes the working directory
while it runs, so run agents in parallel with processes, not threads.
