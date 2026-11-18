"""Score the checker offline against the fixed-code labels.

Input: results/checker_data/<name>.jsonl, written by `python -m harness.export_checker_data <name>`.
The checker only gets the input fields; the label_* fields are used here for scoring.

Usage (Python 3 only, no Docker needed):
    python -m checker.evaluate results/checker_data/B0_run5.jsonl --mode rules
    python -m checker.evaluate results/checker_data/*.jsonl --mode llm --out results/tables/checker_dev.md

Positive class = false reproduction: the test fails on buggy code but does not reproduce
(label_fails and not label_reproduces). The checker "flags" a case when accept is False.
Two populations are reported:
    all failing      every case with label_fails (what the paper's funnel uses)
    test-body fail   only cases whose buggy run is a test-body failure, i.e. what A3 sees
Flaky cases are dropped unless --keep_flaky, because their labels are unreliable.
"""
import argparse
import json
from pathlib import Path

from checker.integration import INPUT_FIELDS, review


def auroc(scores, labels):
    """Probability that a random positive gets a higher score than a random negative."""
    pos = [s for s, y in zip(scores, labels) if y]
    neg = [s for s, y in zip(scores, labels) if not y]
    if not pos or not neg:
        return None
    wins = sum(1.0 if p > n else 0.5 if p == n else 0.0 for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def metrics(rows):
    """rows: dicts with "false_repro" (label) and "flagged" (prediction) and "score"."""
    tp = sum(r["flagged"] and r["false_repro"] for r in rows)
    fp = sum(r["flagged"] and not r["false_repro"] for r in rows)
    fn = sum(not r["flagged"] and r["false_repro"] for r in rows)
    tn = sum(not r["flagged"] and not r["false_repro"] for r in rows)
    precision = tp / (tp + fp) if tp + fp else None
    recall = tp / (tp + fn) if tp + fn else None
    f1 = (2 * precision * recall / (precision + recall)
          if precision is not None and recall is not None and precision + recall else None)
    return {
        "n": len(rows), "false_repro": tp + fn, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": precision, "recall": recall, "f1": f1,
        "accuracy": (tp + tn) / len(rows) if rows else None,
        "auroc": auroc([r["score"] for r in rows], [r["false_repro"] for r in rows]),
        # Of the tests the checker lets through, how many truly reproduce (what A3 cares about).
        "accepted_precision": tn / (tn + fn) if tn + fn else None,
    }


def fmt(x):
    return "-" if x is None else f"{x:.2f}"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="+", help="results/checker_data/<name>.jsonl files")
    parser.add_argument("--mode", choices=["rules", "llm"], default="rules")
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--keep_flaky", action="store_true")
    parser.add_argument("--out", help="also write the table to this markdown file")
    parser.add_argument("--predictions_out", help="per-case verdicts (jsonl) for error analysis; "
                        "default results/checker_eval/<first file>_<mode>.jsonl")
    args = parser.parse_args()

    rows, dropped_flaky = [], 0
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    for path in args.files:
        for line in open(path):
            if not line.strip():
                continue
            data = json.loads(line)
            if not data.get("label_fails"):
                continue  # passing or empty tests are not candidates for a false reproduction
            if data.get("label_flaky") and not args.keep_flaky:
                dropped_flaky += 1
                continue
            case = {k: data.get(k) for k in INPUT_FIELDS}  # labels never reach the checker
            out = review(case, mode=args.mode, threshold=args.threshold)
            usage["prompt_tokens"] += out["prompt_tokens"]
            usage["completion_tokens"] += out["completion_tokens"]
            rows.append({
                "file": Path(path).name, "instance_id": data["instance_id"],
                "condition": data.get("condition"), "run": data.get("run"),
                "buggy_status": data.get("buggy_status"),
                "buggy_failure_kind": data.get("buggy_failure_kind"),
                "false_repro": not data.get("label_reproduces"),
                "flagged": not out["accept"], "score": out["score"],
                "source": out["source"], "reason": out["reason"],
            })

    populations = {
        "all failing": rows,
        "test-body fail (A3 setting)": [r for r in rows if r["buggy_status"] == "fail"],
    }
    lines = [f"# Checker evaluation ({args.mode}, threshold {args.threshold})", "",
             f"Files: {', '.join(Path(f).name for f in args.files)}. "
             f"Positive = false reproduction. Flaky dropped: {dropped_flaky}.", "",
             "| Population | n | False repro | TP | FP | FN | TN | Precision | Recall | F1 | AUROC "
             "| Accepted that reproduce |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, subset in populations.items():
        m = metrics(subset)
        lines.append(f"| {name} | {m['n']} | {m['false_repro']} | {m['tp']} | {m['fp']} | {m['fn']} "
                     f"| {m['tn']} | {fmt(m['precision'])} | {fmt(m['recall'])} | {fmt(m['f1'])} "
                     f"| {fmt(m['auroc'])} | {fmt(m['accepted_precision'])} |")
    if args.mode == "llm":
        lines += ["", f"Judge tokens: {usage['prompt_tokens']} prompt, "
                      f"{usage['completion_tokens']} completion."]
    sources = {}
    for r in rows:
        sources[r["source"]] = sources.get(r["source"], 0) + 1
    lines += ["", "Decided by: " + ", ".join(f"{k} {v}" for k, v in sorted(sources.items()))]
    text = "\n".join(lines) + "\n"
    print(text)

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
    pred_path = Path(args.predictions_out or
                     f"results/checker_eval/{Path(args.files[0]).stem}_{args.mode}.jsonl")
    pred_path.parent.mkdir(parents=True, exist_ok=True)
    with open(pred_path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"per-case verdicts: {pred_path}")


if __name__ == "__main__":
    main()
