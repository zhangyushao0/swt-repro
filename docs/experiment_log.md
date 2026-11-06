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
