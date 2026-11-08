"""Export evaluated predictions in a small, committed file for the checker and the taxonomy.

Raw logs stay on the evaluation machine (they are large). This script copies what the
fix-free checker may use, plus the labels for scoring it:

    input fields (the checker MAY use these):
        instance_id, condition, run, repo, problem_statement, model_patch,
        buggy_status, buggy_failure_kind, buggy_log
    label fields (scoring only, the checker must NOT read them):
        label_fails, label_reproduces, label_flaky, label_fixed_status

Usage:
    python -m harness.export_checker_data B0_run1
Writes results/checker_data/B0_run1.jsonl
"""
import argparse
import json

from harness.common import RESULTS_DIR, REPO_ROOT, read_jsonl
from harness.parse_logs import read_text, test_section

MAX_LOG_CHARS = 20000


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", help="evaluated run under results/eval/, e.g. B0_run1")
    args = parser.parse_args()

    summary = read_jsonl(RESULTS_DIR / "eval" / args.name / "summary.jsonl")
    preds = {p["instance_id"]: p for p in read_jsonl(RESULTS_DIR / "eval" / args.name / "swtbench_predictions.jsonl")}
    tasks = {}
    for split_file in (REPO_ROOT / "data" / "tasks").glob("*.jsonl"):
        for t in read_jsonl(split_file):
            tasks[t["instance_id"]] = t

    rows = []
    for r in summary:
        iid = r["instance_id"]
        first_buggy = r["buggy"][0] if r["buggy"] else {}
        log = ""
        if first_buggy.get("log_path"):
            text = read_text(REPO_ROOT / first_buggy["log_path"])
            if text:
                log = test_section(text)
        if len(log) > MAX_LOG_CHARS:
            log = "...(truncated)...\n" + log[-MAX_LOG_CHARS:]
        rows.append({
            "instance_id": iid,
            "condition": r["condition"],
            "run": r["run"],
            "repo": tasks.get(iid, {}).get("repo"),
            "problem_statement": tasks.get(iid, {}).get("problem_statement"),
            "model_patch": preds.get(iid, {}).get("model_patch", ""),
            "buggy_status": first_buggy.get("status"),
            "buggy_failure_kind": first_buggy.get("failure_kind"),
            "buggy_log": log,
            "label_fails": r["fails"],
            "label_reproduces": r["reproduces"],
            "label_flaky": r["flaky"],
            "label_fixed_status": r["fixed"][0]["status"] if r["fixed"] else None,
        })

    out = RESULTS_DIR / "checker_data" / f"{args.name}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
