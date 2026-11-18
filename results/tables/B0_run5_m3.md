# Results (m3 split, 10 instances, 0 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| B0_run5 | 10 | 1 | 0 | 9 (90.0% [70.0, 100.0]) | 2 (20.0% [0.0, 50.0]) | 77.8% [44.4, 100.0] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| B0_run5 | 0 | 2 | 1 | 0 | 3 | 1 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| B0_run5 | 8955 | 9902 | 0.0073 | 0.0036 | 1.5 | 10 |
