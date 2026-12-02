# Results (test split, 56 instances, 14 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| B0_run21 | 56 | 11 | 0 | 39 (69.6% [57.1, 82.1]) | 15 (26.8% [16.1, 39.3]) | 61.5% [46.2, 76.9] | 0 | 0 |
| A1_run21 | 56 | 10 | 0 | 42 (75.0% [62.5, 85.7]) | 24 (42.9% [30.4, 55.4]) | 42.9% [28.6, 59.5] | 0 | 0 |
| A2_run21 | 56 | 20 | 0 | 28 (50.0% [37.5, 62.5]) | 21 (37.5% [25.0, 50.0]) | 25.0% [10.7, 42.9] | 0 | 0 |
| A2stop_run21 | 56 | 8 | 0 | 44 (78.6% [67.9, 89.3]) | 26 (46.4% [33.9, 58.9]) | 40.9% [27.3, 54.5] | 0 | 0 |
| A3_run21 | 56 | 26 | 0 | 30 (53.6% [41.1, 66.1]) | 18 (32.1% [19.6, 44.6]) | 40.0% [23.3, 56.7] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| B0_run21 | 0 | 4 | 2 | 2 | 5 | 11 | 0 | 0 |
| A1_run21 | 0 | 1 | 1 | 0 | 6 | 10 | 0 | 0 |
| A2_run21 | 0 | 0 | 0 | 0 | 2 | 5 | 0 | 0 |
| A2stop_run21 | 1 | 2 | 1 | 0 | 3 | 11 | 0 | 0 |
| A3_run21 | 0 | 0 | 0 | 0 | 6 | 6 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| B0_run21 | 42670 | 10118 | 0.0093 | 0.0006 | 2.4 | 56 |
| A1_run21 | 1117375 | 21038 | 0.1223 | 0.0051 | 10.4 | 435 |
| A2_run21 | 1917807 | 32119 | 0.2078 | 0.0099 | 201.2 | 590 |
| A2stop_run21 | 888959 | 27721 | 0.1028 | 0.0040 | 189.6 | 373 |
| A3_run21 | 1715468 | 31231 | 0.1872 | 0.0104 | 90.2 | 563 |

## Paired comparison on reproduces (exact McNemar)

| A | B | only A | only B | p-value |
|---|---|---|---|---|
| B0_run21 | A1_run21 | 3 | 12 | 0.035 |
| B0_run21 | A2_run21 | 5 | 11 | 0.210 |
| B0_run21 | A2stop_run21 | 2 | 13 | 0.007 |
| B0_run21 | A3_run21 | 5 | 8 | 0.581 |
| A1_run21 | A2_run21 | 11 | 8 | 0.648 |
| A1_run21 | A2stop_run21 | 7 | 9 | 0.804 |
| A1_run21 | A3_run21 | 9 | 3 | 0.146 |
| A2_run21 | A2stop_run21 | 6 | 11 | 0.332 |
| A2_run21 | A3_run21 | 11 | 8 | 0.648 |
| A2stop_run21 | A3_run21 | 12 | 4 | 0.077 |
