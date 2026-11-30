# Agent findings and final experiment plan

## Scope and ground truth

The final target remains 70 held-out issues. The November 17 main snapshot
contains the scored ten-case pilot, with no committed final test-split results
at the start of this work. Held-out generation and scoring must be reported
separately from prompt or policy development.

Fail-to-pass is a mechanical reproduction signal. It can also arise when the
developer patch changes an unrelated behavior or adds an imported API.
For every final fail-to-pass candidate, audit the assigned issue, test setup,
assertion, and buggy failure evidence. Record on-target, off-target, or
uncertain separately from the raw harness label. The evaluator may use the
fix, while the generator and checker must remain fix-free.

The checker was tuned on development examples. Its 19/22 development catches
are not held-out precision or recall. Freeze the checker commit, rules,
threshold, model, and prompt before scoring the test set. Exclude every tuned
issue, not only an identical prediction row. Report multiple predictions from
one issue as clustered observations.

## A2 trajectory diagnosis

Source: results/predictions/A2_run1.jsonl and its ten saved trajectories.
The per-issue table is results/tables/A2_run1_diagnosis.csv.

- 113 model calls produced five nonempty outputs.
- 34 successful actions repeated an earlier action and identical input.
  Of these, 21 were repeat executions of the same candidate.
- 20 invalid actions attempted run_test before any test existed. Thirteen
  were repeats of a previous invalid action, explaining the earlier log's
  count of 13.
- Two issues never wrote a test, despite using all 12 calls.
- Three empty outputs had at least one earlier executed failing candidate.
  This includes an explicit discard. Recovering every earlier candidate
  would not necessarily improve reproduction.
- Two final candidates were rewritten on the last call and never executed.
- Some nonempty outputs came from implicit end-of-budget return instead of
  an explicit submit. The CSV records both.

These observations motivate a controlled stopping policy before increasing
the budget. They do not measure that policy's effect.

## Controlled experiment

A2stop uses the same A2 model, tools, 12-call cap, and 6,000 completion-token
cap. It blocks repeated identical lookups and candidate executions, gives
state-dependent next-action guidance, and submits the most recent tested
failure when two calls remain. It can restore a previously tested failure
if an unrun final rewrite exhausts the budget. It respects explicit discard
and generation-error exits. It never selects a test using fixed-code labels.

First validate it on three development issues outside m3: django-14608,
matplotlib-23314, and sympy-13031, chosen across three repositories before
observing new outputs. Confirm these Docker environments work, then compare
A2 and A2stop with identical caps. If time permits, add a separately reported
20-call A2 condition. Freeze policy decisions before test.

The required outcome table includes reproduction, false-reproduction rate,
empty outputs, cost, and time. The trajectory table includes executed
submission, repair, repeated calls, invalid actions, and controller submission.
Without actual generation and Docker scoring, no gain is established.

## Ownership and handoff

Krinal owns the runner, stopping policy, diagnosis, generation artifacts,
cost analysis, agent report sections, and saved demo trajectory.
Zunyu owns Docker readiness, exclusions, and scored labels. Docker generation
for A2/A2stop/A3 can run on his host. Jayant owns checker freeze and held-out
checker scoring. Readiness and freeze are awaiting team confirmation.

Before final runs, confirm the test environment list and exclusions, use
traceback-enabled buggy execution consistently across A2/A3, and record the
checker revision. The submitted pilot already documents different A1
response settings and the A2/A3 traceback difference.

## Agent design and limitations for the final report

B0 generates once. A1 adds immutable repository search and viewing. A2 adds
buggy execution and revisions. A3 adds a checker gate. The action protocol
accepts structured action calls and aliases, and rate limits are accounted
for separately from model-generation retries.

The local 3B model and the early hosted runner had protocol failures.
The corrected hosted A1 pilot submitted ten tests and reproduced two.
Consequently, the early 0/10 or 2/10 patch yields cannot establish that the
model's size alone explains performance or that search hurts.

Pilot A2 reproduced three issues while spending many calls on loops and
invalid actions. Pilot A3 submitted fewer tests with zero false submissions,
but only three issues reached its checker in each run. The final study
must report coverage alongside verifier precision.

API charges must include both agent and judge usage. Historical predictions
store judge cost separately, whereas records with cost_includes_checker
already include it in cost_usd. Avoid adding it twice.


## November 30 final generation evidence

Completed B0_run21 and A1_run21 on all 70 test issues with OpenAI gpt-6-luna,
reasoning disabled and matched 12-call / 6,000-completion-token caps.
Both produced 58 nonempty candidates and passed file validation. B0 cost an
estimated $0.011306 and A1 $0.156260; total $0.167566. These are candidate and
generation-cost results, not reproduction measurements. The full table and
trajectory findings are in results/tables/final_generation.md. Docker scores,
A2/A2stop comparisons, A3 generation and held-out checker evaluation remain
pending. Do not claim an improvement from the identical candidate counts.

API ownership matters: scoring saved B0/A1 candidates needs no model key.
A2/A3 generation must use the same OpenAI agent model to isolate scaffolding;
a Groq GPT-OSS generator would be a different-model experiment. A separate
frozen Groq checker judge can be documented, with its own rates and model key.
The agent and checker need not share a provider, but all A3 runs must record
the fixed checker configuration and include its costs.
