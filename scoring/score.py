"""Compute the funnel, failure kinds and cost for one or more evaluated conditions,
and compare conditions with paired statistics.

Usage:
    PY=~/swt-bench/.venv/bin/python
    $PY -m scoring.score B0_run1 A2_run1 --split test
    $PY -m scoring.score B0_run1 A2_run1 --split test --predictions_dir results/predictions --out results/tables/main.md

Each name refers to results/eval/<name>/summary.jsonl (written by harness/run_eval.py).

Metrics (schemas/eval_result.md has the per-instance definitions):
    fail rate            fails / n
    reproduction rate    reproduces / n                    (main metric)
    false-repro rate     (fails and not reproduces) / fails
Rates come with 95% bootstrap confidence intervals. Pairs of conditions are compared on
reproduces with an exact McNemar test.
"""
import argparse
import csv
import random
from collections import Counter
from math import comb
from pathlib import Path

from harness.common import RESULTS_DIR, SPLITS_DIR, read_jsonl, read_split

FAILURE_KINDS = ["syntax", "import", "collection", "setup", "assertion", "exception", "timeout"]


def load_excluded():
    path = SPLITS_DIR / "excluded.csv"
    if not path.exists():
        return set()
    with open(path) as f:
        return {row["instance_id"] for row in csv.DictReader(f)}


def load_summary(name, split=None, excluded=()):
    rows = read_jsonl(RESULTS_DIR / "eval" / name / "summary.jsonl")
    if split:
        keep = set(read_split(split))
        rows = [r for r in rows if r["instance_id"] in keep]
    rows = [r for r in rows if r["instance_id"] not in excluded]
    return {r["instance_id"]: r for r in rows}


def bootstrap_ci(values, n_boot=10000, seed=0):
    """95% percentile bootstrap CI of the mean of a 0/1 list."""
    if not values:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(values)
    means = []
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    return (means[int(0.025 * n_boot)], means[int(0.975 * n_boot) - 1])


def mcnemar_exact(a, b):
    """Exact two-sided McNemar test for paired 0/1 outcomes. Returns (b_only, a_only, p)."""
    a_only = sum(1 for x, y in zip(a, b) if x and not y)
    b_only = sum(1 for x, y in zip(a, b) if y and not x)
    n = a_only + b_only
    if n == 0:
        return b_only, a_only, 1.0
    k = min(a_only, b_only)
    p = sum(comb(n, i) for i in range(0, k + 1)) / 2 ** n
    return b_only, a_only, min(1.0, 2 * p)


def majority_kind(record):
    """Most common failure kind of the buggy runs (None if the test never failed)."""
    kinds = [r["failure_kind"] for r in record["buggy"] if r.get("failure_kind")]
    if not kinds:
        return None
    return Counter(kinds).most_common(1)[0][0]


def funnel(rows):
    n = len(rows)
    fails = [int(r["fails"]) for r in rows]
    repro = [int(r["reproduces"]) for r in rows]
    n_fails = sum(fails)
    n_repro = sum(repro)
    false_repro = [int(r["fails"] and not r["reproduces"]) for r in rows if r["fails"]]
    return {
        "n": n,
        "empty": sum(r["patch_empty"] for r in rows),
        "not_applied": sum((not r["patch_empty"]) and (not r["patch_applied"]) for r in rows),
        "harness_error": sum(r.get("harness_error", False) for r in rows),
        "flaky": sum(r["flaky"] for r in rows),
        "fails": n_fails,
        "fail_rate": n_fails / n if n else 0.0,
        "fail_ci": bootstrap_ci(fails),
        "reproduces": n_repro,
        "repro_rate": n_repro / n if n else 0.0,
        "repro_ci": bootstrap_ci(repro),
        "false_repro_rate": sum(false_repro) / n_fails if n_fails else 0.0,
        "false_repro_ci": bootstrap_ci(false_repro),
    }


def kind_table(rows):
    """Failure kinds among false reproductions and among true reproductions."""
    false_kinds = Counter(majority_kind(r) for r in rows if r["fails"] and not r["reproduces"])
    true_kinds = Counter(majority_kind(r) for r in rows if r["reproduces"])
    return false_kinds, true_kinds


def cost_table(name, ids, predictions_dir):
    path = Path(predictions_dir) / f"{name}.jsonl"
    if not path.exists():
        return None
    preds = {p["instance_id"]: p for p in read_jsonl(path) if p["instance_id"] in ids}
    total = {"prompt_tokens": 0, "completion_tokens": 0, "cost_usd": 0.0, "wall_time_s": 0.0, "steps": 0}
    for p in preds.values():
        meta = p.get("meta") or {}
        for key in total:
            total[key] += meta.get(key) or 0
    return total


def pct(x):
    return f"{100 * x:.1f}%"


def ci(pair):
    return f"[{100 * pair[0]:.1f}, {100 * pair[1]:.1f}]"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="+", help="evaluated runs, e.g. B0_run1 A2_run1")
    parser.add_argument("--split", default=None, help="m3, dev or test (data/splits/<split>.txt)")
    parser.add_argument("--predictions_dir", default=str(RESULTS_DIR / "predictions"))
    parser.add_argument("--out", default=None, help="also write the tables to this markdown file")
    parser.add_argument("--keep_excluded", action="store_true",
                        help="do not drop instances listed in data/splits/excluded.csv")
    args = parser.parse_args()

    excluded = set() if args.keep_excluded else load_excluded()
    summaries = {name: load_summary(name, args.split, excluded) for name in args.names}
    # Compare on the same instances only.
    common_ids = set.intersection(*(set(s) for s in summaries.values()))
    ordered_ids = sorted(common_ids)

    lines = [f"# Results ({args.split or 'all'} split, {len(ordered_ids)} instances, "
             f"{len(excluded)} excluded)", ""]

    lines += ["## Funnel", "",
              "| Condition | n | Empty | Not applied | Fails | Reproduces | False-repro rate | Flaky | Harness err |",
              "|---|---|---|---|---|---|---|---|---|"]
    funnels = {}
    for name, summary in summaries.items():
        rows = [summary[i] for i in ordered_ids]
        f = funnel(rows)
        funnels[name] = f
        lines.append(
            f"| {name} | {f['n']} | {f['empty']} | {f['not_applied']} "
            f"| {f['fails']} ({pct(f['fail_rate'])} {ci(f['fail_ci'])}) "
            f"| {f['reproduces']} ({pct(f['repro_rate'])} {ci(f['repro_ci'])}) "
            f"| {pct(f['false_repro_rate'])} {ci(f['false_repro_ci'])} "
            f"| {f['flaky']} | {f['harness_error']} |")

    lines += ["", "## Failure kinds of false reproductions (heuristic, before manual taxonomy)", "",
              "| Condition | " + " | ".join(FAILURE_KINDS) + " | other |",
              "|---|" + "---|" * (len(FAILURE_KINDS) + 1)]
    for name, summary in summaries.items():
        false_kinds, _ = kind_table([summary[i] for i in ordered_ids])
        other = sum(v for k, v in false_kinds.items() if k not in FAILURE_KINDS)
        lines.append(f"| {name} | " + " | ".join(str(false_kinds.get(k, 0)) for k in FAILURE_KINDS)
                     + f" | {other} |")

    cost_rows = []
    for name in summaries:
        total = cost_table(name, common_ids, args.predictions_dir)
        if total is not None:
            n_repro = funnels[name]["reproduces"]
            per_repro = total["cost_usd"] / n_repro if n_repro else float("nan")
            cost_rows.append(
                f"| {name} | {total['prompt_tokens']} | {total['completion_tokens']} "
                f"| {total['cost_usd']:.2f} | {per_repro:.3f} | {total['wall_time_s'] / 60:.1f} "
                f"| {total['steps']} |")
    if cost_rows:
        lines += ["", "## Cost", "",
                  "| Condition | Prompt tokens | Completion tokens | USD | USD per reproduction | Minutes | Steps |",
                  "|---|---|---|---|---|---|---|"] + cost_rows

    if len(summaries) > 1:
        lines += ["", "## Paired comparison on reproduces (exact McNemar)", "",
                  "| A | B | only A | only B | p-value |", "|---|---|---|---|---|"]
        names = list(summaries)
        for i in range(len(names)):
            for j in range(i + 1, len(names)):
                a = [summaries[names[i]][k]["reproduces"] for k in ordered_ids]
                b = [summaries[names[j]][k]["reproduces"] for k in ordered_ids]
                b_only, a_only, p = mcnemar_exact(a, b)
                lines.append(f"| {names[i]} | {names[j]} | {a_only} | {b_only} | {p:.3f} |")

    text = "\n".join(lines) + "\n"
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"written to {args.out}")


if __name__ == "__main__":
    main()
