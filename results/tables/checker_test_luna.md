# Checker evaluation (llm, threshold 0.5)

Files: B0_run21.jsonl, A1_run21.jsonl, A2_run21.jsonl, A2stop_run21.jsonl. Positive = false reproduction. Flaky dropped: 0. Excluded dropped: 37.

| Population | n | False repro | TP | FP | FN | TN | Precision | Recall | F1 | AUROC | Accepted that reproduce |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all failing | 153 | 67 | 41 | 15 | 26 | 71 | 0.73 | 0.61 | 0.67 | 0.65 | 0.73 |
| test-body fail (A3 setting) | 130 | 53 | 27 | 6 | 26 | 71 | 0.82 | 0.51 | 0.63 | 0.64 | 0.73 |
| B0_run21 (all failing) | 39 | 24 | 19 | 3 | 5 | 12 | 0.86 | 0.79 | 0.83 | 0.76 | 0.71 |
| A1_run21 (all failing) | 42 | 18 | 10 | 5 | 8 | 19 | 0.67 | 0.56 | 0.61 | 0.58 | 0.70 |
| A2_run21 (all failing) | 28 | 7 | 1 | 4 | 6 | 17 | 0.20 | 0.14 | 0.17 | 0.36 | 0.74 |
| A2stop_run21 (all failing) | 44 | 18 | 11 | 3 | 7 | 23 | 0.79 | 0.61 | 0.69 | 0.68 | 0.77 |

Judge tokens: 169529 prompt, 9744 completion.

Decided by: llm 126, rules 27
