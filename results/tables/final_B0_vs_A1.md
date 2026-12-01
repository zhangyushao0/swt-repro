# Results (test split, 56 instances, 14 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| B0_run21 | 56 | 11 | 0 | 39 (69.6% [57.1, 82.1]) | 15 (26.8% [16.1, 39.3]) | 61.5% [46.2, 76.9] | 0 | 0 |
| A1_run21 | 56 | 10 | 0 | 42 (75.0% [62.5, 85.7]) | 24 (42.9% [30.4, 55.4]) | 42.9% [28.6, 59.5] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| B0_run21 | 0 | 4 | 2 | 2 | 5 | 11 | 0 | 0 |
| A1_run21 | 0 | 1 | 1 | 0 | 6 | 10 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| B0_run21 | 42670 | 10118 | 0.0093 | 0.0006 | 2.4 | 56 |
| A1_run21 | 1117375 | 21038 | 0.1223 | 0.0051 | 10.4 | 435 |

## Paired comparison on reproduces (exact McNemar)

| A | B | only A | only B | p-value |
|---|---|---|---|---|
| B0_run21 | A1_run21 | 3 | 12 | 0.035 |
