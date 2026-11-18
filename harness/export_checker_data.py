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
    python -m harness.export_checker_data B0_run1 --tracebacks
Writes results/checker_data/B0_run1.jsonl

--tracebacks: the scored runs of pytest-based repos (astropy, flask, requests, seaborn) use
SWT-bench's --tb=no, so their buggy_log has no traceback. With this flag, each failing
candidate of those repos is run again on the buggy code with harness.exec_tool (--tb=short,
the same log A2/A3 see) and that log becomes buggy_log. The scored log is kept in
buggy_log_scored and the rerun's status in buggy_rerun_status. Django and sympy logs
already contain tracebacks and are not rerun. Needs Docker; labels are unchanged.
"""
import argparse
import json

from harness.common import RESULTS_DIR, REPO_ROOT, read_jsonl
from harness.parse_logs import read_text, test_section

MAX_LOG_CHARS = 20000


def add_tracebacks(rows):
    """Replace buggy_log with a buggy-only rerun that prints tracebacks (see module docstring)."""
    from harness.exec_tool import hides_tracebacks, run_test  # needs the SWT-bench environment

    for row in rows:
        if not row["model_patch"].strip() or not row["label_fails"]:
            continue
        if not hides_tracebacks(row["instance_id"]):
            continue
        out = run_test(row["instance_id"], row["model_patch"], max_log_chars=MAX_LOG_CHARS)
        row["buggy_log_scored"] = row["buggy_log"]
        row["buggy_log"] = out["log"]
        row["buggy_rerun_status"] = out["status"]
        print(f"  {row['instance_id']}: rerun with tracebacks -> {out['status']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("name", help="evaluated run under results/eval/, e.g. B0_run1")
    parser.add_argument("--tracebacks", action="store_true",
                        help="rerun failing pytest-repo candidates on buggy code with tracebacks")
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

    if args.tracebacks:
        add_tracebacks(rows)

    out = RESULTS_DIR / "checker_data" / f"{args.name}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
    print(f"wrote {len(rows)} rows to {out}")


if __name__ == "__main__":
    main()
