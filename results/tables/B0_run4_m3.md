# Results (m3 split, 10 instances, 0 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| B0_run4 | 10 | 4 | 0 | 5 (50.0% [20.0, 80.0]) | 0 (0.0% [0.0, 0.0]) | 100.0% [100.0, 100.0] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| B0_run4 | 0 | 1 | 0 | 0 | 0 | 4 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| B0_run4 | 8151 | 2258 | 0.0000 | n/a | 3.1 | 10 |
