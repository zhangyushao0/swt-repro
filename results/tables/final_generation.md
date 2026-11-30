# Final generation results (unscored)

Model: gpt-6-luna via OpenAI; reasoning disabled; JSON action protocol.
Matched caps: 12 calls and 6,000 total completion tokens per issue.
All 70 test IDs are retained. Neither candidate count nor validation establishes reproduction.

| Run | Cases | Nonempty candidates | Empty | Input tokens | Output tokens | Model calls | Estimated USD | Agent seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| B0_run21 | 70 | 58 | 12 | 51109 | 12390 | 70 | 0.011306 | 182.168 |
| A1_run21 | 70 | 58 | 12 | 1428533 | 26814 | 555 | 0.156260 | 778.159 |

Both files passed harness/check_predictions.py --split test: 70 predictions, 0 errors, 12 empty-patch warnings each.

Recorded generation estimate: $0.1675662 combined, excluding development probes and provider-side costs of any timed-out requests. Cached prompts are charged conservatively at the uncached rate. Agent seconds sum saved per-issue durations and exclude snapshot downloads; they are not total elapsed experiment time.

A1 saved all 70 trajectories, with no generation errors. It has 3 duplicate successful actions and 28 repeated invalid actions. There are 36 invalid actions in total, all rejected test-file paths. Of its 12 empty outputs, 9 ended without a candidate at budget exhaustion and 3 explicitly submitted empty. These are descriptive test-set findings; no prompt or policy is changed using them.

B0 does not save trajectories by design. Test execution, repair and last-run setup-error metrics are inapplicable to B0/A1; zeros in the machine-readable summary do not mean either condition executed its tests.

Pending: Docker scores, strict issue-alignment audit, A2/A2stop dev comparison and final generation, frozen-checker A3 and held-out checker metrics. Cost per confirmed reproduction remains undefined until scoring.
