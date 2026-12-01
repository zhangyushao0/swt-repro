# Checker evaluation (llm, threshold 0.5)

Files: B0_run21.jsonl, A1_run21.jsonl, A2_run21.jsonl, A2stop_run21.jsonl. Positive = false reproduction. Flaky dropped: 0. Excluded dropped: 37.

| Population | n | False repro | TP | FP | FN | TN | Precision | Recall | F1 | AUROC | Accepted that reproduce |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all failing | 153 | 67 | 35 | 16 | 32 | 70 | 0.69 | 0.52 | 0.59 | 0.63 | 0.69 |
| test-body fail (A3 setting) | 130 | 53 | 21 | 7 | 32 | 70 | 0.75 | 0.40 | 0.52 | 0.61 | 0.69 |
| B0_run21 (all failing) | 39 | 24 | 17 | 4 | 7 | 11 | 0.81 | 0.71 | 0.76 | 0.72 | 0.61 |
| A1_run21 (all failing) | 42 | 18 | 8 | 3 | 10 | 21 | 0.73 | 0.44 | 0.55 | 0.60 | 0.68 |
| A2_run21 (all failing) | 28 | 7 | 0 | 4 | 7 | 17 | 0.00 | 0.00 | - | 0.36 | 0.71 |
| A2stop_run21 (all failing) | 44 | 18 | 10 | 5 | 8 | 21 | 0.67 | 0.56 | 0.61 | 0.63 | 0.72 |

Judge tokens: 181121 prompt, 12721 completion.

Decided by: llm 126, rules 27
