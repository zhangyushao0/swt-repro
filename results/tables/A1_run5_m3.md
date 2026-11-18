# Results (m3 split, 10 instances, 0 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| A1_run5 | 10 | 8 | 0 | 2 (20.0% [0.0, 50.0]) | 0 (0.0% [0.0, 0.0]) | 100.0% [100.0, 100.0] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| A1_run5 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| A1_run5 | 26512 | 2142 | 0.0053 | n/a | 7.5 | 23 |
