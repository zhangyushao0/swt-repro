# Checker evaluation (rules, threshold 0.5)

Files: B0_run21.jsonl, A1_run21.jsonl, A2_run21.jsonl, A2stop_run21.jsonl. Positive = false reproduction. Flaky dropped: 0. Excluded dropped: 37.

| Population | n | False repro | TP | FP | FN | TN | Precision | Recall | F1 | AUROC | Accepted that reproduce |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all failing | 153 | 67 | 19 | 19 | 48 | 67 | 0.50 | 0.28 | 0.36 | 0.53 | 0.58 |
| test-body fail (A3 setting) | 130 | 53 | 5 | 10 | 48 | 67 | 0.33 | 0.09 | 0.15 | 0.46 | 0.58 |
| B0_run21 (all failing) | 39 | 24 | 10 | 4 | 14 | 11 | 0.71 | 0.42 | 0.53 | 0.58 | 0.44 |
| A1_run21 (all failing) | 42 | 18 | 3 | 5 | 15 | 19 | 0.38 | 0.17 | 0.23 | 0.48 | 0.56 |
| A2_run21 (all failing) | 28 | 7 | 0 | 4 | 7 | 17 | 0.00 | 0.00 | - | 0.30 | 0.71 |
| A2stop_run21 (all failing) | 44 | 18 | 6 | 6 | 12 | 20 | 0.50 | 0.33 | 0.40 | 0.55 | 0.62 |

Decided by: rules 153
