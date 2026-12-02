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

## 2026-12-01  A3 on the test split with a gpt-6-luna judge  (Zunyu)
- Question: does gating submissions on the fix-free checker (A3) help an executing agent on
  held-out data, with every condition on the same model?
- Judge model: the frozen checker (rules, prompt, weights and threshold from `8b950fc`) with
  gpt-6-luna as the LLM judge instead of gpt-oss-120b on Groq, so A3's agent and judge use the
  same model as B0/A1/A2/A2stop. `checker/judge.py` now sends the agents' OpenAI/OpenRouter
  settings (no temperature, reasoning off, JSON mode, provider pinned to OpenAI, no fallback)
  and keeps the first JSON object of a reply; for single-object replies (Groq) the parse is
  unchanged. Rules were not touched after seeing the held-out results.
- Judge check before the run, same 153 held-out failing tests as Jayant's evaluation
  (`results/tables/checker_test_luna.md`, `results/checker_eval/test_luna.jsonl`):

  | Judge | Precision | Recall | AUROC | Accepted that reproduce |
  |---|---|---|---|---|
  | gpt-oss-120b (frozen) | 0.69 | 0.52 | 0.63 | 0.69 |
  | gpt-6-luna | 0.73 | 0.61 | 0.65 | 0.73 |

  126 judge calls, none failed (no rules fallback), 169,529 prompt + 9,744 completion tokens.
- A3_run21: `agents.run A3 --split test --max-steps 12 --completion-tokens 6000
  --checker checker.integration:review --a3-submit-on-accept`, OpenRouter, rates 0.10/0.50.
  One moderation HTTP 400 (same false positive as A2); resumed with --resume, nothing skipped.
  70 predictions, 36 submissions, 0 generation errors, 706 model calls, USD 0.232 including
  the checker (42 checker calls, USD 0.006). `results/tables/final_generation_A3_run21.json`.
- Scored with 3 reps, 0 flaky, 0 harness errors. On the 56 scored issues
  (`results/tables/final_all_with_A3_run21.md`): 26 empty, 30 fail, 18 reproduce (32.1%
  [19.6, 44.6]), false-repro rate 40.0% (12/30), USD 0.187. McNemar: A3 vs A2 p=0.648
  (11 vs 8 discordant), A3 vs A2stop p=0.077 (12 vs 4), A3 vs B0 p=0.581.
- Where the 56 issues went: 30 reached the checker and were accepted (18 reproduce, 12 false
  reproductions); 5 were reviewed and rejected every time; 7 never produced a test-body failure,
  so the runner never let the checker review them (e.g. sympy-14817 and sympy-15011, where the
  bug itself raises SyntaxError during collection); 14 never asked the checker (looping, as in A2).
  The judge accepted 30 of the 34 tests it reviewed; the rules rejected 2 (sympy-13480 NameError,
  the same rule failure as in the held-out evaluation).
- What we learned: the checker did not help inside the agent. False reproductions that survive
  the agent's own test runs are the ones a fix-free checker cannot see (as in the offline A2
  result), while the gate and the rejections turned 12 issues into no test. A checker needs
  validation on more than ten issues before it gates submissions.

## 2026-12-01  Held-out checker evaluation on the test split  (Jayant)
- Question: what are the frozen checker's real precision and recall, on data it was never tuned on?
- Setup: checker frozen at `8b950fc` before seeing any test data (config in `schemas/checker.md`).
  Test split, B0_run21, A1_run21, A2_run21, A2stop_run21, 14 excluded issues dropped
  (`data/splits/excluded.csv`). No overlap with the m3 issues used for tuning. 153 failing tests
  from 53 issues: 67 false reproductions, 86 real. No flaky cases. Evaluation-only changes:
  `--exclude`, per-run rows, resumable output, longer waits on Groq 429s (no verdict changes).
- Result (positive = false reproduction; 95% CIs from a bootstrap over issues, since one issue
  contributes up to four tests). Tables `results/tables/checker_test_{rules,llm}.md`, per-case
  verdicts `results/checker_eval/test_{rules,llm}.jsonl`:

  | Mode | TP | FP | FN | TN | Precision | Recall | AUROC | Accepted that reproduce |
  |---|---|---|---|---|---|---|---|---|
  | rules | 19 | 19 | 48 | 67 | 0.50 [0.28, 0.77] | 0.28 [0.16, 0.42] | 0.53 [0.40, 0.66] | 0.58 |
  | rules + LLM judge | 35 | 16 | 32 | 70 | 0.69 [0.50, 0.89] | 0.52 [0.37, 0.68] | 0.63 [0.48, 0.77] | 0.69 [0.55, 0.81] |

  Base rate: 56% of failing tests are real reproductions; 69% of the tests the checker accepts
  are. A3 setting (test-body failures only, n = 130): precision 0.75, recall 0.40, 7 of 77 real
  reproductions rejected, accepted precision 0.69 vs base 0.59. Judge: 126 cases,
  181,121 prompt + 12,721 completion tokens (about USD 0.035), no failed calls.
- The m3 numbers (P 1.00, R 0.86, AUROC 0.93) did not hold. They came from 7 real reproductions
  on 10 issues the rules were written for.
- Hard rules are the main source of wrong rejections: 27 hard rejections, only 14 correct. 13 of
  the 16 wrongly rejected tests come from 4 issues where the bug itself raises the error the rule
  blames on the test: sympy-13480 (`NameError` inside sympy's `hyperbolic.py`), sympy-15011 and
  sympy-14817 (sympy raises `SyntaxError` on the issue's input), django-15213 (the bug produces
  invalid SQL, labeled `setup` by the harness). The rules never check whether the error comes
  from the test file or the project. sklearn-13496 (feature request: "unexpected keyword
  `warm_start`" is the right reproduction) was pushed toward rejection by the API-mismatch
  signal, but the judge accepted it.
- The judge alone, on the 126 cases it decided: precision 0.88, recall 0.40. Against rules only
  it changed 27 decisions, 23 correctly. Most misses (32 tests, 17 issues, 18 tests on sympy)
  are tests that hit the right code but assert a wrong value, which a fix-free checker cannot
  see (the "right bug, wrong oracle" case from m3).
- A2 false reproductions (7) were all missed: tests that survived A2's own execution loop look
  like real reproductions to both rules and judge.
- What we learned: a fix-free checker helps modestly (accepted precision 0.56 -> 0.69) and the
  judge is worth its cost, but hard rules tuned on 10 issues do not generalize. Not changed after
  seeing these results; a version that only fires when the error is raised in the test file
  would be the next thing to try, on dev.

## 2026-11-30 Final agent preparation and A2 diagnosis (Krinal)

- Synced main at 1b568317. Added split selection and optional A2stop without
  changing the default A2 policy. A2stop blocks duplicate execution/lookups
  and reserves submission for an executed failing candidate.
- Recomputed all ten A2_run1 trajectories. There were 35 duplicate actions
  (21 duplicate executions), 20 invalid run-before-write actions, and
  13 repeated invalid actions. Three empty outputs had an earlier tested
  failure, and two final rewrites were unrun. Detailed table:
  results/tables/A2_run1_diagnosis.csv.
- Twenty-two agent tests and 21 checker tests passed. The stopping policy's
  outcome effect is unmeasured until controlled development runs are scored.
- Saved Groq key verified with a tiny JSON request. Current reported token
  quota was 8,000 per minute. Docker test-environment readiness, exclusions,
  and checker freeze are awaiting confirmation.
- See docs/final_agent_findings.md for the professor-feedback mapping,
  dev-only comparison, held-out plan, and report material.

## 2026-11-17  Checker on all m3 runs, logs with tracebacks  (Jayant)
- Question: does the checker hold up on runs it was not tuned on, now that the checker data has tracebacks?
- What changed: Zunyu re-exported `results/checker_data/` with tracebacks. One rule fix: pytest prints
  `fixture 'runner' not found` without the `FixtureLookupError` name, so the missing-fixture rule never
  fired; it now matches the message.
- Data: m3, B0_run4, B0_run5, A1_run5, A1_run6, A2_run1 (A3 runs left out, they already used the
  checker). 29 tests fail on buggy code, 7 reproduce, 22 are false reproductions. No flaky cases.
  A1_run6 and A2_run1 (13 failing tests) are new since the checker was written.
- Result (positive = false reproduction), `results/tables/checker_m3_rules.md`, `checker_m3_llm.md`:

  | Mode | Caught (TP) | Missed (FN) | Wrongly rejected (FP) | Precision | Recall | F1 | AUROC |
  |---|---|---|---|---|---|---|---|
  | rules | 15 | 7 | 0 | 1.00 | 0.68 | 0.81 | 0.86 |
  | rules + LLM judge | 19 | 3 | 0 | 1.00 | 0.86 | 0.93 | 0.93 |

  Test-body failures only (what A3 sees): rules + judge 14/17 caught, 0 of 7 real ones rejected.
  Judge: 19 cases, 34,354 prompt + 1,948 completion tokens (about USD 0.006).
- Tracebacks fixed the old flask-5063 miss (B0_run5): the log now shows `flask routes` exiting with
  code 2, and the judge rejects it.
- Still missed, all three in A1_run6: astropy-14995, django-11797, django-13033. Each test hits the
  reported bug but asserts the wrong result (django-13033 expects a table `orion_onemodel` that
  does not exist), so it also fails on the fixed code. Without the fix the buggy log looks like a
  real reproduction. This "right bug, wrong oracle" kind is the main limit of a fix-free checker.
- Caveat: still small (7 real reproductions). The fixture rule was found on this data.
- Next: dev split once B0/A1/A2 are scored there.

## 2026-11-17 Checker accounting reconciled with final M3 runner (Krinal)

- Reconciled PR 3 with main after Zunyu completed A1_run6, A2_run1, A3_run1,
  and A3_run2. Preserved action aliases, rate-limit waits, unchanged-candidate
  approval, and optional automatic submission on approval.
- Checker trajectories now retain score, source, findings, tokens, and
  per-call USD. New prediction metadata separates generation and checker
  usage and includes both in standard totals, marked cost_includes_checker.
  Historical M3 predictions retain their original separate cost fields.
- Nineteen agent tests passed against the checker integration with mocked
  paid verdicts, including the existing automatic-submission tests.
- Final pilot reproduction counts are 2/10 B0, 2/10 A1, 3/10 A2,
  1/10 A3, and 2/10 A3 with automatic submission. The comparison table
  and existing experiment entries remain the source for scored results.

## 2026-11-17  A3 runs 1 and 2 on m3 with the checker  (Zunyu)
- Question: does the fix-free checker (`checker.integration:review`, rules + gpt-oss judge)
  as a verifier remove false reproductions, and what does it cost in submitted tests?
- Setup: GPT-OSS 120B on Groq, same budgets as A2 (12 calls, 6,000 completion tokens),
  `exec_tool` logs now include tracebacks. Checker LLM usage is recorded separately in
  `meta.checker_*` (new).
- Runner fix found during the run: rerunning the same candidate cleared the checker's
  approval. In django-12470 the model got approval, reran the unchanged test and lost it.
  Now a rerun keeps the approval if the test still fails; any rewrite still clears it.
- A3 run 1 (original A3 rules after that fix) and A3 run 2 (new `--a3-submit-on-accept`:
  submit as soon as the checker approves; otherwise identical). In run 1 the model kept
  rewriting the test after approval (astropy, django-12470), which threw the approved test
  away; run 2 checks how much of A3's loss comes from this.
- Result (no harness errors, no flaky instances):

  | Run | Non-empty | Fails | Reproduces | False-repro rate | Agent USD | Checker USD |
  |---|---:|---:|---:|---:|---:|---:|
  | A2 run 1 | 5 | 5 | 3 (astropy, django-12470, sympy) | 40% | 0.040 | - |
  | A3 run 1 | 1 | 1 | 1 (sympy) | 0% | 0.042 | 0.0008 |
  | A3 run 2 | 2 | 2 | 2 (astropy, django-12470) | 0% | 0.038 | 0.0010 |

- Checker decisions: only 3 of 10 issues per run ever reached the checker (a test-body
  failure is required first). Run 1: 3 approvals. Run 2: 2 approvals, 1 rejection
  (django-13033, where A2 submitted a false reproduction). No false reproduction was
  submitted in either A3 run.
- What we learned: the checker does remove false reproductions, but A3 loses most issues
  before the checker is ever asked (no runnable failing test within 12 calls), and gpt-oss
  does not reliably submit after approval. Submitting on approval recovers part of that.
  Differences are not significant with 10 issues (McNemar A2 vs A3 run 1: p = 0.5).

## 2026-11-17  Tracebacks for exec_tool and checker data  (Zunyu)
- Question (from Jayant): the checker misjudged flask because the log is cut off; can the
  checker data include tracebacks?
- Cause: SWT-bench runs pytest-based repos (astropy, flask, requests) with `--tb=no`, so a
  failing test only shows `FAILED test_x - AssertionErr...`. Django and sympy print
  tracebacks anyway; seaborn's command has no `--tb=no`.
- What changed: `harness/exec_tool.py` now replaces `--tb=no` with `--tb=short` (A2/A3 see
  tracebacks from now on; `tracebacks=False` restores the scored command). The scored
  evaluation is unchanged. `export_checker_data --tracebacks` reruns each failing candidate
  of those repos on the buggy code with `exec_tool` and stores that log in `buggy_log`
  (scored log kept in `buggy_log_scored`). Re-exported B0 run 4/5, A1 run 5/6, A2 run 1.
- Result: 7 reruns; 6 have the same status as the scored run. A2 run 1 flask was scored
  `fail`/`exception` but is really an error at setup (`fixture 'runner' not found`); with
  the traceback it is classified `error`/`setup`. Labels are unchanged.
- What we learned: without tracebacks our parser treats pytest `ERROR` lines (setup errors)
  as ordinary failures. To fix in `parse_logs` before the full runs.
- Note: A2 run 1 was generated without tracebacks in its tool logs; A3 and later runs have
  them.

## 2026-11-17  A2 run 1 and A1 run 6 on m3, runner fix  (Zunyu)
- Question: does execution feedback (A2) reduce false reproductions compared with B0 and A1,
  with the same model (GPT-OSS 120B on Groq) and budgets (12 calls, 6,000 completion tokens)?
- What changed (`agents/run.py`, tests in `tests/test_agents.py`):
  1. A one-case smoke test showed that gpt-oss often calls an action by name (`run_test`,
     `search`, ...) instead of `regression_action`, or answers with a plain-text JSON action.
     Groq rejected both (`400 tool_use_failed`) and the runner counted it as a network error.
     Each action name is now registered as an alias tool, and `tool_choice` is `auto`.
  2. 429s used up the same 3 retries, so cases ended with an empty patch. A 429 now waits
     (at most 60 s per try, then retries) without using up an attempt; a wait over 20 min
     stops the run so it can be continued with `--resume`. `rate_limit_wait_s` is recorded.
  3. Model errors now record the provider's reason in `generation_error`.
- A1 run 5 is not valid: 8 of its 10 empty patches were this runner bug (the model never got
  past step 1-3), not model behavior. A1 run 6 repeats it with the same settings
  (`--a1-lookups 2`) after the fix and replaces it.
- Groq free tier also has a 200K tokens/day limit for gpt-oss-120b; A2 needs about 22K tokens
  per issue, so the run stopped after 7 issues. We moved to Groq's Developer tier
  (pay as you go, same price) to finish.
- Data: `m3`, 3 reruns each. Tables: [m3 comparison](../results/tables/m3_comparison.md).
- Result (no harness errors, no flaky instances):

  | Run | Non-empty | Fails on buggy code | Reproduces | False-repro rate | USD |
  |---|---:|---:|---:|---:|---:|
  | B0 run 5 | 9 | 9 | 2 (astropy, sympy) | 78% | 0.007 |
  | A1 run 6 | 10 | 8 | 2 (django-12470, sympy) | 75% | 0.012 |
  | A2 run 1 | 5 | 5 | 3 (astropy, django-12470, sympy) | 40% | 0.040 |

  Paired McNemar on reproduces: all p = 1.0 (10 instances).
- A2 trajectories (`python -m scoring.trajectories results/predictions/A2_run1.jsonl`):
  all 5 submissions were run before submission; 5 issues ran out of the 12 calls without a
  submission (no runner errors); 9 issues contain repeated identical actions (35 loops);
  13 invalid actions (mostly `run_test` before any test was written).
- What we learned: running the test before submitting filters out many false reproductions
  (false-repro rate 75-78% -> 40%) but A2 also gives up on half of the issues within
  12 calls, at about 3x the cost of A1. The step budget, not the model's ability to write
  a test, is A2's main loss.
- Next: checker data for A1 run 6 and A2 run 1 is in `results/checker_data/`; A3 with the
  checker; tracebacks in the checker data and in `exec_tool` logs.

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

## 2026-11-17  Docker scoring of the m3 pilots  (Zunyu)
- Question: how many of the generated tests really reproduce the bug, and how many only
  look like reproductions (fail on the buggy code for the wrong reason)?
- Data: `m3` (10 instances), 3 reruns each, B0 run 4 (Qwen 2.5 3B), B0 run 5 and
  A1 run 5 (GPT-OSS 120B on Groq). Tables: [m3 comparison](../results/tables/m3_comparison.md).
- Result (no harness errors, no flaky instances):

  | Run | Non-empty | Fails on buggy code | Reproduces | False reproductions |
  |---|---:|---:|---:|---:|
  | B0 run 4 (Qwen 3B) | 6 | 5 | 0 | 5 / 5 |
  | B0 run 5 (GPT-OSS 120B) | 9 | 9 | 2 (astropy, sympy) | 7 / 9 (78%) |
  | A1 run 5 (GPT-OSS 120B) | 2 | 2 | 0 | 2 / 2 |

- Failure analysis of B0 run 5 (first-guess kinds, to be refined by the taxonomy):
  3 tests never ran their body (2 import errors, 1 error while creating test data), e.g.
  django-12470 imports models `Parent`/`Child` that do not exist in the `lookup` app, and
  django-11797 creates users without the required email field. 4 tests ran and failed, but
  still fail after the developer fix (wrong assertion or a different behavior than the issue).
- What we learned: "the test fails" is a poor signal. 9/9 B0 run 5 tests fail on the buggy
  code, yet only 2 are real reproductions. This is the gap that A2 (execution feedback)
  and A3 (fix-free checker) are meant to close. With 10 instances the differences between
  runs are not significant (exact McNemar p = 0.5).
- Next: A2 with the same Groq model; checker data for B0 run 5 is in
  `results/checker_data/B0_run5.jsonl`.

## 2026-11-17 Hosted A1 with bounded exploration (Krinal)

- **Setup.** [A1 run 5](../results/predictions/A1_run5.jsonl) used GPT-OSS 120B
  on Groq on the same ten cases as B0 run 5. The A1 adapter registered a local
  action and capped exploration at two lookups, submitting the first valid
  candidate. To reduce rate-limit delays, requests used low reasoning,
  up to 1,800 completion tokens, and the two most recent action exchanges
  with the original issue. The total cap remained 6,000 completion tokens.
- **Iteration.** A1 run 3 used text JSON and produced 1/10 patches. The
  [interrupted A1 run 4](../results/diagnostics/A1_run4.partial.jsonl) explored
  and drafted a valid patch on its first case, then exhausted model requests
  before submission. A separate diagnostic confirmed HTTP 429 at the
  account's 8,000-token-per-minute limit. Run 4 stopped before the second
  case finished.
- **Result.** A1 run 5 produced 2/10 nonempty patches and
  passed the prediction format check. 8 cases exhausted model requests.
  The runner recorded 23 model responses, 26,512
  input tokens, 2,142 output tokens, and
  450 seconds of generation wall time. Estimated recorded
  usage cost USD 0.00526. Usage from rejected requests is unknown.
- **Trajectory.** All ten traces were present. 10/10 cases used at least
  one lookup, with 18 successful lookups, 0 repeated
  successful actions, and 1 repeated invalid
  actions. Execution, repair, and last-run import/setup metrics are
  inapplicable to A1. See [A1 traces](../results/trajectories/A1_run5/).
- **Interpretation.** Hosted B0 produced 9/10 applicable patches. The
  comparison uses the same model and issues with different response formats
  and reasoning settings. It measures pilot patch yield. Reproduction
  rates, A2, and A3 still depend on Docker and checker availability.

## 2026-11-17 Hosted B0 pilot (Krinal)

- **Setup.** GPT-OSS 120B on Groq, the same ten functional development cases,
  one successful model response per issue, and the same 6,000-token cap.
  Rates used for estimates were USD 0.15 input and USD 0.60 output per million tokens.
- **Result.** [B0 run 5](../results/predictions/B0_run5.jsonl) produced 9/10
  nonempty patches. All nine passed Git's patch check. The prediction format check
  had zero errors and flagged the empty requests case. Recorded usage was 8,955
  input tokens, 9,902 output tokens, and 89 seconds of generation wall time.
  The estimated cost of the recorded usage was USD 0.00728.
- **Change and effect.** Replaced local Qwen inference with Groq and requested JSON
  responses. Patch yield rose from 6/10 to 9/10. The model and serving environment
  both changed. Docker scoring is needed to measure reproduction.

## 2026-11-17 Hosted A1 JSON pilot (Krinal)

- [A1 run 3](../results/predictions/A1_run3.jsonl) used the same ten issues,
  model, rates, and total completion cap as hosted B0, with a 12-step agent cap.
  It produced one nonempty patch and nine empty rows after exhausted model retries.
  All ten trajectories were saved. The prediction checker reported zero errors
  and nine empty-patch warnings.
- Groq returned `tool_use_failed` in the inspected case because the model
  attempted to call an undeclared repository tool. Clarifying the text
  instructions and testing strict JSON alone did not resolve that case.
  Registering one local function restored a valid search in the smoke test.
- Recorded usage was 4,117 input tokens, 810 output tokens, and 361 seconds,
  with USD 0.00110 in estimated cost. Usage from rejected requests is unknown.

## 2026-11-17 Milestone 3 paired generation pilot (Krinal)

- **Setup.** Same ten cases for both conditions. Qwen 2.5 3B via local Ollama,
  up to 12 model steps and 6,000 completion tokens per case, with one call
  for B0. Both token rates were USD 0 per million. This convenience subset
  consists of development cases where the developer test reproduced.
  Counts describe the pilot and do not estimate held-out performance.

| Run | Patches | Empty | Model steps | Input tokens | Output tokens | Recorded seconds |
|---|---:|---:|---:|---:|---:|---:|
| [B0 run 4](../results/predictions/B0_run4.jsonl) | 6 / 10 | 4 | 10 | 8,151 | 2,258 | 187 |
| [A1 run 1](../results/predictions/A1_run1.jsonl) | 0 / 10 | 10 | 11 | 8,746 | 1,236 | 197 |
| [A1 run 2](../results/predictions/A1_run2.jsonl) | 0 / 10 | 10 | 34 | 33,171 | 3,394 | 1,112 |

- **Verification.** Both runs passed the prediction format check with their empty
  patches reported as warnings. All six B0 patches passed Git's patch check.
  Astropy and seaborn generated test functions under existing test directories.
  Flask and requests produced empty patches. Their collection behavior remains
  unmeasured until Docker scoring.
- **A1 failure analysis.** All ten trajectories ended with a submit action before
  any valid candidate was written. A1 run 1 had zero repeated successful tool
  calls, including zero search or file-view calls. Execution and repair metrics
  are inapplicable because A1 has no execution tool.
- **A1 iteration.** Prompted the agent to explore and draft first, and rejected empty
  submissions unless the model explicitly opted to discard. The rerun also passed
  the format check with ten empty-patch warnings. Yield stayed at 0/10.
  All ten trajectories were present. There were zero repeated successful tool
  calls and 18 repeated invalid actions. Two cases exhausted the model retries.
  Logged token totals include only provider responses received.
- **Remaining evaluation.** Score the B0/A1 pilot in the Docker harness. A2 needs
  a Linux/WSL2 host with the SWT-bench environment. A3 also needs Jayant's checker.
  The 70-case held-out run remains a final evaluation task.

## 2026-11-12 B0 local model pilot (Krinal)

- **Question.** Can a local one-shot model produce usable prediction files for the 10
  Milestone 3 development cases?
- **Setup.** Qwen 2.5 3B through Ollama, one model call per issue and a 6,000-token
  completion cap. All three runs used the same 10 cases.

| Run | Change | Nonempty patches | Empty predictions |
|---|---|---:|---:|
| [B0 run 1](../results/predictions/B0_run1.jsonl) | Initial one-shot prompt | 0 / 10 | 10 / 10 |
| [B0 run 2](../results/predictions/B0_run2.jsonl) | Simplified action and suggested a tracked test directory | 0 / 10 | 10 / 10 |
| [B0 run 3](../results/predictions/B0_run3.jsonl) | Added Ollama JSON response mode | 6 / 10 | 4 / 10 |

- **Failure analysis.** Sampled responses copied a placeholder path, appended a second
  action, or used Python triple-quoted strings in JSON. The revised prompt improved path
  selection in sampled replies. Four empty predictions remain in run 3.
- **Verification and cost.** Run 3 passed the prediction format check with four empty-patch
  warnings. The six nonempty patches passed Git's patch check. The run used 8,151 prompt
  tokens, 2,258 completion tokens, and 103 seconds of recorded generation time, with
  no API charges.
- **Next.** Score B0 in Docker, run A1 with the same model and budget, and compare the
  outcomes and cost on the same cases. The pilot measures patch yield. Reproduction
  rates and the 70-case held-out evaluation are pending. A2 requires the Docker harness.
  A3 also requires the checker.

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



## 2026-11-30: OpenAI connection and development smoke tests

Switched final generation from Groq GPT-OSS 120B to OpenAI `gpt-6-luna`
after the user selected their existing $4.93 API credit. Earlier models remain
separate experiments. Official standard prices checked November 30:
https://developers.openai.com/api/docs/models/gpt-6-luna
($0.10 input / $0.50 output per million tokens). Estimates charge all prompt
tokens at the uncached rate. A tiny connectivity request succeeded (HTTP 200,
11 input / 4 output tokens). No key is stored in these artifacts.

The OpenAI adapter uses JSON-object responses, max_completion_tokens,
reasoning_effort=none and no temperature parameter. This request configuration
is held constant across the new agent conditions. Agent tests: 24 passed;
checker tests: 21 passed. Checker HTTP compatibility is separate and still
requires coordination before A3.

Development-only checks, fixed at 12 calls / 6,000 completion tokens:
- B0_run20, django-14608: one nonempty candidate; 314 input / 176 output,
  estimated $0.0001194. No Docker outcome claim.
- A1_run20, django-14608: empty submission after nine calls; exploration did
  not lead to a written test. Estimated $0.0023746.
- A1_run22, matplotlib-23314 and sympy-13031: one nonempty candidate across
  two cases, one generation error. Estimated $0.0021554.
The detailed generation/trajectory summary is
results/tables/openai_dev_generation.json. These cases are not final test data.
B0 has no trajectory by design; execution metrics are inapplicable to B0/A1.

Started B0_run21 and A1_run21 on the untouched 70-case test split with these
same settings. No tuning uses their generated candidates or evaluation labels.
The baseline was interrupted by a Git snapshot fetch timeout, preserved its
completed rows, and resumed with a separate snapshot download cache to avoid
concurrent Git lock conflicts. Repository download time is outside the saved
per-issue agent wall time. Completion and scoring results will be logged below.

The earlier Groq baseline stopped after seven cases and is preserved as
results/diagnostics/B0_test_groq_run10.partial.jsonl. It is incomplete and must
not be pooled into the OpenAI comparison or reported as a 70-case result.


### Trajectory metric correction

Legacy view_file traces record the file path but omit the requested starting
line. Counting only paths incorrectly treats different windows of one file
as duplicate actions. The summarizer and A2 diagnosis now distinguish returned
windows from the immutable snapshot. The pilot A2 duplicate-action total is
34 (previously 35); duplicate test executions remain 21. This also removes
spurious loops from the OpenAI development summary. A regression check covers
two distinct windows followed by an actual duplicate window.


### Completed OpenAI B0/A1 test generation

B0_run21 and A1_run21 each contain all 70 test IDs, with 58 nonempty
candidates and 12 empty outputs. Each passes check_predictions.py --split test
with zero errors and only the twelve empty-patch warnings. Both have zero
recorded generation errors. B0 used 51,109 input / 12,390 output tokens,
70 calls, estimated $0.0113059. A1 used 1,428,533 input / 26,814 output tokens,
555 calls, estimated $0.1562603. Combined final generation estimate is
$0.1675662. This excludes development probes; actual cached-input charges may
be lower. No reproduction outcome is available yet.

A1's saved traces show 36 invalid test-path actions (28 repeated invalid
attempts) and 3 duplicate successful actions. Nine empty outputs reached the
budget without a candidate; three explicitly submitted empty. This is final
behavior analysis only, not a basis for tuning and rerunning this test split.
B0 has no saved trajectory by design; execution metrics are inapplicable to
B0/A1. Detailed table: results/tables/final_generation.md and JSON counterpart.

Resuming snapshot-download interruptions did not regenerate completed cases.
The A1 download cache reused immutable baseline objects with independent Git
locks; B0 finished from the completed A1 cache. Both prediction files retain
identical model/settings per run. Scoring still requires the Docker host.
Agent tests now total 25 passed after the view-window metric regression check.


## 2026-12-01: Final test scoring of B0, A1, A2 and A2stop (Zunyu)

### A2 and A2stop generation through OpenRouter

A2_run21 and A2stop_run21 were generated on the 70 test IDs with
openai/gpt-6-luna through OpenRouter, pinned to the OpenAI provider with no
fallback (snapshot openai/gpt-6-luna-20260922). Reasoning stays disabled and
the caps match B0/A1: 12 calls and 6,000 completion tokens per issue. B0/A1
were generated directly against api.openai.com.

Through OpenRouter, luna with reasoning disabled often answers with two or
three JSON actions in a row, or with a short note before the JSON. Direct
OpenAI runs showed neither. The runner now keeps the first JSON object on the
OpenRouter path only (`first_json_object`, recorded in settings as
`first_json_action`); the direct OpenAI path is unchanged. Dev smoke runs
20 (before the fix) and 23 (after) on django-14608, matplotlib-23314 and
sympy-13031 were used only to check the protocol (results/predictions/
A2*_run20.jsonl and A2*_run23.jsonl); they are not final results. Turning reasoning on would also avoid the problem but would
change the model setting relative to B0/A1, so it was not used.

OpenAI's moderation rejected a prompt four times during these runs
(HTTP 400 "prompt was flagged as potentially violating our usage policy"),
twice in each condition. The launch script resumed the run with --resume and
the same case completed on the next attempt; no case was skipped. The first
A2 attempt also crashed on a git fetch race because A2 and A2stop shared
.venv/agent-repos; each condition then used its own --cache copy.

Generation (unscored), from scoring/generation_summary.py
(results/tables/final_generation_all_run21.json):

| Run | Submissions | No submission | Model calls | Issues with loops | Repeated invalid actions | Repaired / opportunities | Estimated USD |
|---|---:|---:|---:|---:|---:|---:|---:|
| A2_run21 | 43 | 27 | 739 | 22 | 7 | 7 / 13 | 0.2605 |
| A2stop_run21 | 59 | 11 | 476 | 0 | 38 | 1 / 11 | 0.1326 |

Both files pass check_predictions.py --split test with 0 errors.

### Gold check on the test split and exclusions

sanity_gold_run2 ran the developer tests on all 70 test IDs, 3 reps. The
matplotlib env image exec.env.x86_64.bc7872d535a60a6ea04d27 (unpinned
environment.yml with gtk4) hung in the conda solve for over two hours and held
the build lock that the gold run and both generators waited on. The image was
rebuilt under the same tag with `python=3.11` added to the environment.yml;
the original setup script installs python=3.11 right after the solve anyway,
and the later pip step pins numpy and the other core packages, so the
resulting environment matches (Python 3.11.18, numpy 1.25.2). The same image
is used by every condition. Gold rep1 of matplotlib-23964 and -23987 had
failed on the hung build and was rerun for those two IDs only.

Final gold: 69/70 fail on the buggy code, 56/70 reproduce, 1 flaky
(matplotlib-23987: test_compressed1 failed after the fix in one of three reps),
0 harness errors. `harness.update_excluded sanity_gold_run2` writes 14 test
exclusions to data/splits/excluded.csv: 13 gold_not_repro and 1 gold_flaky.

### Results (56 test instances after exclusions)

Full tables: results/tables/final_all_run21.md (and final_B0_vs_A1.md).

| Condition | Empty | Fails | Reproduces | False-repro rate | USD | USD per reproduction |
|---|---:|---:|---:|---:|---:|---:|
| B0_run21 | 11 | 39 (69.6%) | 15 (26.8%) | 61.5% | 0.0093 | 0.0006 |
| A1_run21 | 10 | 42 (75.0%) | 24 (42.9%) | 42.9% | 0.1223 | 0.0051 |
| A2_run21 | 20 | 28 (50.0%) | 21 (37.5%) | 25.0% | 0.2078 | 0.0099 |
| A2stop_run21 | 8 | 44 (78.6%) | 26 (46.4%) | 40.9% | 0.1028 | 0.0040 |

Exact McNemar on reproduces: B0 vs A1 p=0.035 (3 vs 12 discordant),
B0 vs A2stop p=0.007 (2 vs 13), B0 vs A2 p=0.210, and no significant
difference among A1, A2 and A2stop (p >= 0.33). No error, flaky or harness
error remains in any condition. A3 waits on a checker adapter for luna.
