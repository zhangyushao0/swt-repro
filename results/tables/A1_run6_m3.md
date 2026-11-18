# Results (m3 split, 10 instances, 0 excluded)

## Funnel

| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |
|---|---|---|---|---|---|---|---|---|
| A1_run6 | 10 | 0 | 0 | 8 (80.0% [50.0, 100.0]) | 2 (20.0% [0.0, 50.0]) | 75.0% [50.0, 100.0] | 0 | 0 |

## Failure kinds of false reproductions (heuristic, before manual taxonomy)

| Condition | syntax | import | collection | setup | assertion | exception | timeout | other |
|---|---|---|---|---|---|---|---|---|
| A1_run6 | 0 | 0 | 0 | 0 | 2 | 4 | 0 | 0 |

## Cost

| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |
|---|---|---|---|---|---|---|
| A1_run6 | 58878 | 5810 | 0.0123 | 0.0062 | 3.4 | 39 |
