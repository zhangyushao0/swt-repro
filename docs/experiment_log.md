# Experiment log

Add one entry per experiment, newest first. Milestone 3 and the final report are written from this.

Template:

```
## YYYY-MM-DD  <short name>  (<who>)
- Question / hypothesis:
- What changed:
- Data: dev or test, which instances, which run
- Result: (numbers, link to results/ file)
- What we learned / next:
```

## 2026-11-17  Rule-based checker on m3 labels  (Jayant)
- Question: can a checker without the developer fix tell real reproductions from false ones?
- What changed: first checker (`checker/`, interface in `schemas/checker.md`), rules only, threshold 0.5.
- Data: m3, `results/checker_data/` B0_run5, B0_run4, A1_run5 from `feat/m3-eval`. 16 tests fail
  on buggy code, 2 reproduce (B0_run5 astropy, sympy), 14 are false reproductions. No flaky cases.
- Result (positive = false reproduction):

  | Version | Caught (TP) | Missed (FN) | Wrongly rejected (FP) | Precision | Recall | AUROC |
  |---|---|---|---|---|---|---|
  | first rules | 8 | 6 | 0 | 1.00 | 0.57 | 0.89 |
  | + third-party crash, setUp crash, SimpleTestCase DB guard | 12 | 2 | 0 | 1.00 | 0.86 | 0.96 |
  | + LLM judge (gpt-oss-120b on Groq, same as B0_run5) | 13 | 1 | 0 | 1.00 | 0.93 | 0.98 |

  LLM run: 8 cases went to the judge (the other 8 were settled by hard rules), 14,107 prompt +
  816 completion tokens (about USD 0.0026 at 0.15/0.60 per M). The judge caught django-14155
  (asserts `match.func is my_view`, but the issue is only about `__repr__`) and agreed with the
  rules on the other cases. It accepted both real reproductions.

  Hard rules caught import/collection errors (4), `NameError` in the test (3) and the Django
  SimpleTestCase misuse (1). The new soft rules caught both seaborn tests (pandas in the image
  raises `OptionError` inside site-packages) and the A1 django test whose `setUp` data breaks a
  NOT NULL constraint.
- Caveat: the second version was written after looking at these same 16 cases, so its numbers
  are optimistic. n is tiny (2 true reproductions). Real numbers must come from the test split.
- Still missed: flask-5063 (B0_run5). pytest runs with `--tb=no`, so the buggy log only says
  `AssertionErr...` and neither the rules nor the judge can see why `flask routes` failed; the
  judge assumed it was the reported bug. Exporting a log with tracebacks for the checker would help.
- Next: same evaluation on dev once B0/A1/A2 are scored there; give A3 the checker.

## 2026-11-08  Harness validation on the m3 subset  (Zunyu)
- Question: does the harness grade known cases correctly on all 10 Milestone 3 instances
  (6 repositories: astropy, django, seaborn, flask, requests, sympy)?
- Data: `m3` (10 instances). Developer tests with 3 reps; always-failing test with 1 rep.
- Result:

  | Prediction | Fails | Reproduces | Flaky | Harness errors | Failure kind |
  |---|---|---|---|---|---|
  | gold (developer test) | 10/10 | 10/10 | 0 | 0 | - |
  | always_fail | 10/10 | 0/10 | 0 | 0 | assertion 10/10 |

  Every always-failing test is counted as a false reproduction, and every developer test
  as a real one, consistently over 3 reps. Exact McNemar gold vs always_fail: p = 0.002.
- Bugs found and fixed:
  1. pytest with `--tb=no` truncates the summary line to `- Asser...`, so 2 assertion
     failures (flask, requests) were labeled `exception`. Added a pattern for it.
  2. Runs interrupted earlier (Docker stopped) left instances without a report or base run,
     which were silently graded. They are now `harness_error`.
- Also on the interrupted dev run: 3 django instances (15388, 15902, 17087) look fail-to-pass
  in our parser but are not resolved by SWT-bench's official check, so they were not put in
  `m3`. To investigate before the full dev/test runs.
- Time: with images built, one rep over 10 instances took about 3-6 minutes with 3 workers.

## 2026-11-05  Harness validation on one instance  (Zunyu)
- Question: does our wrapper around SWT-bench grade known cases correctly?
- What changed: first version of `harness/run_eval.py`, `harness/parse_logs.py`, `scoring/score.py`.
- Data: dev, `sympy__sympy-14774`, 3 reps per prediction.
- Result (all 3 reps agree):

  | Prediction | Buggy | Fixed | Fails | Reproduces |
  |---|---|---|---|---|
  | gold (developer test) | fail (assertion) | pass | yes | yes |
  | always_fail | fail (assertion) | fail | yes | no (false reproduction) |
  | always_pass | pass | pass | no | no |
  | empty patch | - | - | no | no |

  Buggy-only tool (`harness/exec_tool.py`) on `sympy__sympy-20590`: developer test -> fail/assertion;
  a test importing a missing module -> error/import; a test with a syntax error -> error/syntax.
  About 20-30 s per call (most of it is `pip install -e .` inside the eval script).
- Bugs found and fixed while validating:
  1. Fixed-side status was `no_tests` for the gold test: model tests were computed separately per
     side, so an edited existing test that passes after the fix looked unchanged. Now one set of
     model tests (changed on either side) is used for both sides.
  2. sympy prints syntax errors without a traceback, so they were `no_tests`. Added crash patterns.
  3. Stratified allocation could drop small repos to 0 (seaborn had 0 dev instances). Fixed and
     the split was regenerated before any experiment used it.
- Cost of evaluation: first rep of an instance runs 6 executions (pred, gold, base x buggy/fixed),
  later reps only 2. Roughly 1 min per execution. Docker images: about 2 GB per environment;
  dev needs 18 environments, all 100 instances need 23.
- Next: gold + always_fail on all 30 dev instances to build `data/splits/excluded.csv`.
