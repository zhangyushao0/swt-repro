"""Build data/splits/excluded.csv from the gold sanity run.

An instance is excluded when the environment itself is broken, so no method could
succeed on it:
    harness_error   the Docker image did not build or the run crashed
    gold_not_repro  the developer's own test does not reproduce the bug in our setup
    gold_flaky      the developer's own test gives different results across reruns

Usage (after evaluating sanity_gold on a split):
    python -m harness.update_excluded sanity_gold_run1

Existing rows for other instances are kept, so dev and test can be added one at a time.
"""
import argparse
import csv

from harness.common import RESULTS_DIR, SPLITS_DIR, read_jsonl


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("gold_run", help="name under results/eval/, e.g. sanity_gold_run1")
    args = parser.parse_args()

    rows = read_jsonl(RESULTS_DIR / "eval" / args.gold_run / "summary.jsonl")
    path = SPLITS_DIR / "excluded.csv"
    excluded = {}
    if path.exists():
        with open(path) as f:
            for row in csv.DictReader(f):
                excluded[row["instance_id"]] = row["reason"]

    for r in rows:
        iid = r["instance_id"]
        excluded.pop(iid, None)  # re-decide instances covered by this run
        if r.get("harness_error"):
            excluded[iid] = "harness_error"
        elif r["flaky"]:
            excluded[iid] = "gold_flaky"
        elif not r["reproduces"]:
            excluded[iid] = "gold_not_repro"

    with open(path, "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["instance_id", "reason"])
        for iid in sorted(excluded):
            writer.writerow([iid, excluded[iid]])
    print(f"{len(excluded)} excluded instances written to {path}")
    for iid in sorted(excluded):
        print(f"  {iid}: {excluded[iid]}")


if __name__ == "__main__":
    main()
