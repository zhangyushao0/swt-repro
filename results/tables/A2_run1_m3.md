# Results (m3 split, 10 instances, 0 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| A2_run1 | 10 | 5 | 0 | 5 (50.0% [20.0, 80.0]) | 3 (30.0% [10.0, 60.0]) | 40.0% [0.0, 80.0] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| A2_run1 | 0 | 1 | 0 | 0 | 0 | 1 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| A2_run1 | 216526 | 12319 | 0.0399 | 0.0133 | 22.3 | 113 |
