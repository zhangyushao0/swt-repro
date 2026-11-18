# Results (m3 split, 10 instances, 0 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| A3_run1 | 10 | 9 | 0 | 1 (10.0% [0.0, 30.0]) | 1 (10.0% [0.0, 30.0]) | 0.0% [0.0, 0.0] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| A3_run1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| A3_run1 | 229974 | 12162 | 0.0418 | 0.0418 | 21.8 | 120 |
