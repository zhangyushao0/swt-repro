# Checker evaluation (llm, threshold 0.5)

Files: B0_run4.jsonl, B0_run5.jsonl, A1_run5.jsonl, A1_run6.jsonl, A2_run1.jsonl. Positive = false reproduction. Flaky dropped: 0.

| Population | n | False repro | TP | FP | FN | TN | Precision | Recall | F1 | AUROC | Accepted that reproduce |
|---|---|---|---|---|---|---|---|---|---|---|---|
| all failing | 29 | 22 | 19 | 0 | 3 | 7 | 1.00 | 0.86 | 0.93 | 0.93 | 0.70 |
| test-body fail (A3 setting) | 24 | 17 | 14 | 0 | 3 | 7 | 1.00 | 0.82 | 0.90 | 0.91 | 0.70 |

Judge tokens: 34354 prompt, 1948 completion.

Decided by: llm 19, rules 10
