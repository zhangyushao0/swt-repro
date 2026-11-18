# Harness Guide

How to use the evaluation harness: set it up, hand it your predictions, and read the
results. This guide does not prescribe how the agents or the checker work internally; it
only defines what goes in and what comes out.

Questions or problems: open a GitHub issue or ask in the group chat.

---

## 1. The big picture

```
 data/tasks/<split>.jsonl          (issue text + repo + commit; no answers)
            |
            v
   your agent writes a test  ----->  results/predictions/<condition>_run<k>.jsonl
                                                  |
                                                  v
                          harness (Docker): runs each test 3 times on the buggy code
                          and on the code with the developer fix
                                                  |
                     +----------------------------+-----------------------------+
                     v                            v                             v
 results/eval/<name>/summary.jsonl     results/tables/<name>.md     results/checker_data/<name>.jsonl
 (one record per instance)             (funnel, failure kinds,      (inputs + labels for the
                                        cost, significance)          checker and the taxonomy)
```

- **Real reproduction**: the test fails on the buggy code AND passes after the developer
  fix is applied (in all 3 reruns).
- **False reproduction**: the test fails on the buggy code but for the wrong reason, so it
  still fails after the fix (or fails differently).

Everyone runs the harness on their own machine (section 2). Commit the predictions and the
evaluation outputs, so the whole team works from the same files.

---

## 2. Setup (once)

Requirements:

- Linux, or Windows with WSL2 (run everything inside the WSL shell)
- Docker (Docker Desktop with WSL integration on Windows)
- Python 3.9+ and git
- Disk: about 30-40 GB for the 10 Milestone 3 instances; about 100 GB for all 100 instances
- 16 GB RAM is enough

```bash
git clone https://github.com/zhangyushao0/swt-repro.git
cd swt-repro
cp .env.example .env                  # fill in your LLM key if your code needs it
bash harness/setup_swtbench.sh        # pinned SWT-bench checkout in ~/swt-bench (+ its venv)
PY=~/swt-bench/.venv/bin/python       # run all harness scripts with this python, from the repo root
$PY -m pytest tests -q                # unit tests, no Docker needed
```

Check that everything works by evaluating the developer's own tests on the Milestone 3
instances. The first run builds the Docker images (about an hour for `m3`); later runs
reuse them.

```bash
$PY -m harness.make_sanity_preds
$PY -m harness.run_eval --predictions results/predictions/sanity_gold.jsonl \
    --condition sanity_gold --run 1 --split m3 --reps 1
```

The last line should report `reproduces=10` (all 10 developer tests reproduce).

---

## 3. Instance lists

| Split | File | Size | Use |
|---|---|---|---|
| `m3` | `data/splits/m3.txt` | 10 | **Milestone 3.** A subset of `dev` on which the developer's own test reproduces. |
| `dev` | `data/splits/dev.txt` | 30 | Tuning prompts, the checker threshold, etc. |
| `test` | `data/splits/test.txt` | 70 | Final reported results. Do not tune on it. |

The task inputs for each split are in `data/tasks/<split>.jsonl`, one JSON object per line:

```json
{
  "instance_id": "django__django-11797",
  "repo": "django/django",
  "repo_url": "https://github.com/django/django.git",
  "base_commit": "3346b78a8a872286a245d1e77ef4718fc5e6be1a",
  "version": "3.1",
  "created_at": "2019-09-20T02:23:19Z",
  "problem_statement": "Filtering on query result overrides GROUP BY of internal query ..."
}
```

These are the only task fields an agent may use. The dataset also contains the developer
fix, the developer tests and the issue comments (`hints_text`); they are left out on
purpose because they leak the answer. Please read tasks from `data/tasks/` and not from
the HuggingFace dataset directly.

---

## 4. The predictions file

### 4.1 File name and location

```
results/predictions/<condition>_run<k>.jsonl
```

`<condition>` is `B0`, `A1`, `A2`, `A3` (letters and digits only). `<k>` is the generation
run, starting at 1. Example: `results/predictions/B0_run1.jsonl`.

### 4.2 One line per instance

Every instance in the split must have exactly one line. If the agent gave up, write the
line with `"model_patch": ""`.

```json
{
  "instance_id": "django__django-11797",
  "model_name_or_path": "B0",
  "model_patch": "diff --git a/tests/lookup/test_repro.py b/tests/lookup/test_repro.py\nnew file mode 100644\n--- /dev/null\n+++ b/tests/lookup/test_repro.py\n@@ -0,0 +1,12 @@\n+...\n",
  "meta": {
    "llm": "deepseek-chat",
    "prompt_tokens": 5123,
    "completion_tokens": 812,
    "cost_usd": 0.0021,
    "wall_time_s": 14.2,
    "steps": 1,
    "trajectory_path": "results/trajectories/B0_run1/django__django-11797.json"
  }
}
```

| Field | Required | Meaning |
|---|---|---|
| `instance_id` | yes | From `data/tasks/<split>.jsonl`. |
| `model_name_or_path` | yes | The condition name; must match the file name (`B0` for `B0_run1.jsonl`). |
| `model_patch` | yes | The test as a git diff (see 4.3). Empty string = no test. |
| `meta.llm` | recommended | Model name, for the report. |
| `meta.prompt_tokens`, `meta.completion_tokens` | recommended | Totals over all LLM calls for this instance. |
| `meta.cost_usd` | recommended | Total cost for this instance. |
| `meta.wall_time_s` | recommended | Total time for this instance. |
| `meta.steps` | recommended | Number of LLM calls / agent steps (1 for one-shot). |
| `meta.trajectory_path` | for agents | Path of the step log (see 4.5). Omit for B0. |

The cost table is built only from `meta`, so missing values show up as zeros.

### 4.3 How to make `model_patch`

`model_patch` is a standard git diff with paths relative to the repository root.
One way to make it:

```bash
git clone https://github.com/django/django.git
cd django
git checkout <base_commit>                       # from data/tasks
# ... write or edit the test file, e.g. tests/lookup/test_repro.py ...
git add -N tests/lookup/test_repro.py            # makes new files show up in git diff
git diff > ../my_test.diff                       # this text is the model_patch
git checkout . && git clean -fd                  # reset before the next instance
```

Or in Python, for a new file only (no checkout needed):

```python
def new_file_patch(path, content):
    lines = content.splitlines()
    body = "".join("+" + line + "\n" for line in lines)
    return (f"diff --git a/{path} b/{path}\n"
            f"new file mode 100644\n"
            f"--- /dev/null\n"
            f"+++ b/{path}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n" + body)
```

(The same helper is in `harness/make_sanity_preds.py`.)

### 4.4 Where the test must go so that it actually runs

The harness runs only the test files that appear in `model_patch`, with the repository's
own test command. A test in the wrong place or in the wrong style is not run (status
`no_tests`).

| Repository | Test command used | Put the test in | Test style |
|---|---|---|---|
| django/django | `./tests/runtests.py <module>` | `tests/<app>/test_<name>.py` (an existing app folder, e.g. `tests/lookup/`) | `unittest.TestCase` or `django.test.TestCase` / `SimpleTestCase` methods named `test_*`. Plain functions are **not** collected. |
| sympy/sympy | `bin/test <file>` | `sympy/<module>/tests/test_<name>.py` | Module-level functions `def test_*():` with plain `assert`. Classes are **not** collected. |
| sphinx-doc/sphinx | `tox -epy39 -- <file>` (pytest) | `tests/test_<name>.py` | pytest functions `def test_*():` |
| all other repos (astropy, matplotlib, seaborn, flask, requests, xarray, pylint, pytest, scikit-learn) | `pytest <file>` | next to the existing tests, e.g. `astropy/nddata/tests/`, `tests/` | pytest functions `def test_*():` or classes `class Test*:` |

Rules for all repositories:

- Change **only test files**. Do not edit library code, `setup.py`, `pyproject.toml`,
  `requirements.txt` or config files.
- Prefer a **new file** (e.g. `test_repro.py`) over editing an existing test file. Editing
  is allowed, but a broken edit can make the whole existing file fail.
- File names must start with `test_` (django also accepts `tests.py`).
- No network access, no GUI, no extra packages: the test runs in a fixed environment.
- Keep it short and focused on the bug from the issue.

### 4.5 Trajectory file (A1-A3 only)

One JSON file per instance at `meta.trajectory_path`, a list of steps in order:

```json
[
  {"step": 1, "action": "search",    "input": "GROUP BY subquery", "output": "..."},
  {"step": 2, "action": "view_file", "input": "django/db/models/sql/query.py", "output": "..."},
  {"step": 3, "action": "write_test", "input": "<test patch>", "output": ""},
  {"step": 4, "action": "run_test",  "input": "<test patch>", "output": "<log>", "status": "error"},
  {"step": 5, "action": "write_test", "input": "<fixed test patch>", "output": ""},
  {"step": 6, "action": "run_test",  "input": "<test patch>", "output": "<log>", "status": "fail"},
  {"step": 7, "action": "submit",    "input": "<final test patch>", "output": ""}
]
```

`action` is one of `search`, `view_file`, `write_test`, `run_test`, `checker`, `submit`.
For `run_test`, copy `status` from the execution tool (section 7). The trajectory metrics
("ran its test before submitting", "fixed the error after a failed run", ...) are computed
from these fields, so other keys are fine but these must be present. Long outputs can be
truncated.

### 4.6 Self-check

Needs only Python 3, no Docker:

```bash
python harness/check_predictions.py results/predictions/B0_run1.jsonl --split m3
```

It checks the file name, required fields, that every instance of the split has exactly
one line, that `model_patch` is a real git diff, that only test files are changed, and
that `meta` is filled in. Fix all `ERROR` lines; `WARNING` lines are advisory.

---

## 5. Evaluate

```bash
PY=~/swt-bench/.venv/bin/python
$PY -m harness.run_eval --predictions results/predictions/B0_run1.jsonl --condition B0 --run 1 --split m3
$PY -m scoring.score B0_run1 --split m3 --out results/tables/B0_run1_m3.md
$PY -m harness.export_checker_data B0_run1
```

- `run_eval` runs every test 3 times (use `--reps 1` for a quick look while developing;
  report numbers with the default 3). Add `--max_workers 2` or more to run instances in
  parallel if your machine has the cores and memory.
- `--collect_only` re-reads existing logs without running Docker again.
- Time: about 1-2 minutes per instance per rerun once the images exist, so 10 instances
  x 3 reruns is roughly 30-60 minutes.

Then commit the outputs together with your predictions:

```
results/predictions/B0_run1.jsonl
results/trajectories/B0_run1/            (agents only)
results/eval/B0_run1/summary.jsonl
results/tables/B0_run1_m3.md
results/checker_data/B0_run1.jsonl
```

Raw logs (`results/logs/`) stay on your machine; they are git-ignored.

To compare conditions, pass several runs to `score`:

```bash
$PY -m scoring.score B0_run1 A2_run1 --split m3 --out results/tables/m3_B0_vs_A2.md
```

---

## 6. What comes back

### 6.1 `results/eval/<name>/summary.jsonl`

One record per instance. The fields you will use most:

| Field | Meaning |
|---|---|
| `fails` | The test did not pass on the buggy code in all 3 reruns (fail, error or timeout). The naive "looks reproduced" signal. |
| `reproduces` | Official SWT-bench success in all 3 reruns: the test fails on the buggy code and passes with the developer fix. **Main metric.** |
| `fails and not reproduces` | False reproduction. |
| `flaky` | The 3 reruns disagreed. |
| `patch_empty`, `patch_applied` | No test / the diff did not apply to the repository. |
| `harness_error` | The harness or Docker failed; not the agent's fault. Rerun these. |
| `buggy[i]`, `fixed[i]` | Per rerun: `status`, `failure_kind`, `tests`. |

Per-run `status` values:

| status | meaning |
|---|---|
| `pass` | every test from the patch passed |
| `fail` | a test ran and failed (assertion or exception inside the test) |
| `error` | the test could not run properly: syntax, import, collection or setup error |
| `timeout` | the test command timed out |
| `no_tests` | the patch applied but none of its tests ran (often: wrong place or style, see 4.4) |
| `not_applied` | the diff did not apply |
| `harness_error` | Docker or harness problem |

`failure_kind` is a heuristic guess from the log text. It is a starting point for the
manual failure taxonomy (a)-(e), not the taxonomy itself.

Full definitions: `schemas/eval_result.md`.

### 6.2 `results/tables/<name>.md`

Markdown tables ready for the report: the funnel (fails, reproduces, false-reproduction
rate, each with a 95% bootstrap CI), failure kinds of false reproductions, cost (from
`meta`), and an exact McNemar test when several conditions are compared.

### 6.3 `results/checker_data/<name>.jsonl`

For the checker and the failure taxonomy. One row per instance:

- inputs the checker **may** use: `instance_id`, `condition`, `run`, `repo`,
  `problem_statement`, `model_patch`, `buggy_status`, `buggy_failure_kind`, `buggy_log`
- labels for scoring only, the checker **must not** read them: every field starting with
  `label_` (`label_fails`, `label_reproduces`, `label_flaky`, `label_fixed_status`)

A false reproduction in this file is a row with `label_fails` true and
`label_reproduces` false.

The scored runs of pytest-based repos (astropy, flask, requests) use SWT-bench's `--tb=no`,
so their `buggy_log` only says `FAILED test_x`. To get tracebacks, export with:

```bash
$PY -m harness.export_checker_data B0_run1 --tracebacks
```

This reruns each failing candidate of those repos on the buggy code with `exec_tool`
(the same log A2/A3 see) and puts that log in `buggy_log`; the scored log stays in
`buggy_log_scored`. Labels do not change. Django and sympy logs already have tracebacks.

---

## 7. Running a test during generation (A2/A3)

A2 and A3 run their candidate test on the buggy code while they work. The harness
provides this as a function that uses exactly the same Docker image and test command as
the evaluation, but **never applies the developer fix**:

```python
from harness.exec_tool import run_test

out = run_test("django__django-11797", test_patch, timeout=300)
out["status"]        # pass / fail / error / timeout / no_tests / not_applied / harness_error
out["failure_kind"]  # first guess: syntax / import / collection / setup / assertion / exception / timeout
out["tests"]         # {test name: PASSED / FAILED / ERROR}
out["log"]           # test output with tracebacks (last 6000 characters)
out["duration_s"]    # about 20-30 s per call
```

Run the agent with `~/swt-bench/.venv/bin/python` from the repo root so that
`harness.exec_tool` can be imported (install your agent's own packages into that venv, e.g.
`~/swt-bench/.venv/bin/pip install openai`). From the command line:

```bash
$PY -m harness.exec_tool django__django-11797 my_test.diff
```

Notes:
- The log includes tracebacks: pytest's `--tb=no` from the scored command is replaced with
  `--tb=short` here (pass `tracebacks=False` to get the scored command exactly). Status
  and failure kind are the same either way. Runs before 2026-11-17 evening (A2 run 1) did
  not have tracebacks.
- `status == "fail"` only means the test failed on the buggy code. It does not tell you
  whether it failed for the right reason; that is the research question.
- Use processes, not threads, if you run several agents in parallel (the tool changes
  the working directory while it runs).

---

## 8. Other useful commands

| Command | What it does |
|---|---|
| `$PY -m harness.make_sanity_preds` | Known-answer predictions (`gold`, `always_fail`, `always_pass`, `empty`) to check the harness. |
| `$PY -m harness.update_excluded sanity_gold_run1` | Exclude instances whose own developer test does not reproduce (`data/splits/excluded.csv`; `score` drops them). |
| `$PY -m harness.tasks` | Regenerate `data/tasks/*.jsonl` (only if a split changes). |
| `docker image prune` / `docker rmi <image>` | Free disk space. Images are rebuilt automatically when needed. |

---

## 9. If you cannot run Docker

Generate and self-check the predictions file (section 4), commit it, and ask in the
group chat for someone with the harness to run section 5 for you. A2/A3 agents need the
execution tool while they run, so they have to run on a machine with the harness.

---

## 10. FAQ

**My test shows `no_tests`.** It was not collected. Check section 4.4: wrong folder, file
name not starting with `test_`, plain functions in django, or a class in sympy.

**My test shows `not_applied`.** The diff does not match the repository at `base_commit`.
Make the diff from a checkout of exactly that commit, with paths relative to the repo root.

**The test fails on the buggy code. Is that good?** Not necessarily. Look at
`failure_kind`: `import`, `syntax`, `collection` or `setup` almost always mean a false
reproduction. Only `reproduces` tells you for sure.

**Can I look at the developer fix to debug my agent?** For debugging your own code, fine,
but never put it (or `hints_text`) into an agent prompt or the checker input.

**Why 3 reruns?** Some tests are flaky. A reproduction only counts if all 3 reruns agree.

**`harness_error` on some instances.** Usually Docker stopped or ran out of disk. Make sure
Docker is running and rerun the same command; finished instances are skipped.

**Something else is broken.** Open a GitHub issue with the command you ran and the error.
