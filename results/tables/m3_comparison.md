# Results (m3 split, 10 instances, 0 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| B0_run5 | 10 | 1 | 0 | 9 (90.0% [70.0, 100.0]) | 2 (20.0% [0.0, 50.0]) | 77.8% [44.4, 100.0] | 0 | 0 |
| A1_run6 | 10 | 0 | 0 | 8 (80.0% [50.0, 100.0]) | 2 (20.0% [0.0, 50.0]) | 75.0% [50.0, 100.0] | 0 | 0 |
| A2_run1 | 10 | 5 | 0 | 5 (50.0% [20.0, 80.0]) | 3 (30.0% [10.0, 60.0]) | 40.0% [0.0, 80.0] | 0 | 0 |
| A3_run1 | 10 | 9 | 0 | 1 (10.0% [0.0, 30.0]) | 1 (10.0% [0.0, 30.0]) | 0.0% [0.0, 0.0] | 0 | 0 |
| A3_run2 | 10 | 8 | 0 | 2 (20.0% [0.0, 50.0]) | 2 (20.0% [0.0, 50.0]) | 0.0% [0.0, 0.0] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| B0_run5 | 0 | 2 | 1 | 0 | 3 | 1 | 0 | 0 |
| A1_run6 | 0 | 0 | 0 | 0 | 2 | 4 | 0 | 0 |
| A2_run1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |
| A3_run1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| A3_run2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| B0_run5 | 8955 | 9902 | 0.0073 | 0.0036 | 1.5 | 10 |
| A1_run6 | 58878 | 5810 | 0.0123 | 0.0062 | 3.4 | 39 |
| A2_run1 | 216526 | 12319 | 0.0399 | 0.0133 | 22.3 | 113 |
| A3_run1 | 229974 | 12162 | 0.0418 | 0.0418 | 21.8 | 120 |
| A3_run2 | 198513 | 13195 | 0.0377 | 0.0188 | 17.5 | 100 |

## Paired comparison on reproduces (exact McNemar)

| A | B | only A | only B | p-value |
|---|---|---|---|---|
| B0_run5 | A1_run6 | 1 | 1 | 1.000 |
| B0_run5 | A2_run1 | 0 | 1 | 1.000 |
| B0_run5 | A3_run1 | 1 | 0 | 1.000 |
| B0_run5 | A3_run2 | 1 | 1 | 1.000 |
| A1_run6 | A2_run1 | 0 | 1 | 1.000 |
| A1_run6 | A3_run1 | 1 | 0 | 1.000 |
| A1_run6 | A3_run2 | 1 | 1 | 1.000 |
| A2_run1 | A3_run1 | 2 | 0 | 0.500 |
| A2_run1 | A3_run2 | 1 | 0 | 1.000 |
| A3_run1 | A3_run2 | 1 | 2 | 1.000 |
