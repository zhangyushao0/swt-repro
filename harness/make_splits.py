"""Sample 100 SWT-bench Lite instances, stratified by repository, and split them
into 30 dev / 70 test.

Usage:
    python -m harness.make_splits            # writes data/splits/{dev,test}.txt and instances.csv
    python -m harness.make_splits --seed 7

The output is committed to git and must not change after experiments start.
Instances whose Docker image fails to build are listed in data/splits/excluded.csv
by harness/run_eval.py; they stay in the split files and are reported, not resampled.
"""
import argparse
import csv
import random
from collections import defaultdict

from harness.common import SPLITS_DIR, load_instances


def allocate(counts, total):
    """Split `total` across groups proportionally to `counts` (largest remainder method).

    Every group gets at least one slot when total allows it.
    """
    n = sum(counts.values())
    exact = {k: total * c / n for k, c in counts.items()}
    alloc = {k: int(v) for k, v in exact.items()}
    for k in alloc:
        if alloc[k] == 0 and counts[k] > 0:
            alloc[k] = 1
    # Fix the sum: add to the largest remainders or remove from the largest groups.
    while sum(alloc.values()) < total:
        k = max(exact, key=lambda key: (exact[key] - alloc[key], counts[key]))
        alloc[k] += 1
    while sum(alloc.values()) > total:
        # Never take the last slot away from a group.
        candidates = [key for key in alloc if alloc[key] > 1]
        k = max(candidates, key=lambda key: (alloc[key] - exact[key], alloc[key]))
        alloc[k] -= 1
    return alloc


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--n_total", type=int, default=100)
    parser.add_argument("--n_dev", type=int, default=30)
    args = parser.parse_args()

    instances = load_instances()
    print(f"SWT-bench Lite has {len(instances)} instances")

    by_repo = defaultdict(list)
    for iid in sorted(instances):
        by_repo[instances[iid]["repo"]].append(iid)

    rng = random.Random(args.seed)
    n_per_repo = allocate({r: len(ids) for r, ids in by_repo.items()}, args.n_total)
    sampled = {}
    for repo in sorted(by_repo):
        ids = by_repo[repo][:]
        rng.shuffle(ids)
        sampled[repo] = ids[: n_per_repo[repo]]

    # Second stratified allocation for the dev part, so dev and test have the same repo mix.
    n_dev_per_repo = allocate({r: len(ids) for r, ids in sampled.items()}, args.n_dev)
    dev, test = [], []
    for repo in sorted(sampled):
        k = n_dev_per_repo[repo]
        # Keep at least one test instance per repo when the repo has 2+ samples.
        if k >= len(sampled[repo]) and len(sampled[repo]) > 1:
            k = len(sampled[repo]) - 1
        dev += sampled[repo][:k]
        test += sampled[repo][k:]

    SPLITS_DIR.mkdir(parents=True, exist_ok=True)
    (SPLITS_DIR / "dev.txt").write_text("\n".join(sorted(dev)) + "\n")
    (SPLITS_DIR / "test.txt").write_text("\n".join(sorted(test)) + "\n")
    with open(SPLITS_DIR / "instances.csv", "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["instance_id", "repo", "split"])
        for iid in sorted(dev + test):
            writer.writerow([iid, instances[iid]["repo"], "dev" if iid in dev else "test"])

    print(f"seed={args.seed}  dev={len(dev)}  test={len(test)}")
    print(f"{'repo':30s} {'lite':>5s} {'dev':>4s} {'test':>5s}")
    for repo in sorted(sampled):
        n_dev = sum(1 for i in dev if instances[i]["repo"] == repo)
        n_test = sum(1 for i in test if instances[i]["repo"] == repo)
        print(f"{repo:30s} {len(by_repo[repo]):5d} {n_dev:4d} {n_test:5d}")


if __name__ == "__main__":
    main()
