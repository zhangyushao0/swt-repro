# Checker evaluation (rules, threshold 0.5)

Files: B0_run4.jsonl, B0_run5.jsonl, A1_run5.jsonl, A1_run6.jsonl, A2_run1.jsonl. Positive = false reproduction. Flaky dropped: 0.

| Population | n | False repro | TP | FP | FN | TN | Precision | Recall | F1 | AUROC | Accepted that reproduce |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all failing | 29 | 22 | 15 | 0 | 7 | 7 | 1.00 | 0.68 | 0.81 | 0.86 | 0.50 |
| test-body fail (A3 setting) | 24 | 17 | 10 | 0 | 7 | 7 | 1.00 | 0.59 | 0.74 | 0.82 | 0.50 |

Decided by: rules 29
