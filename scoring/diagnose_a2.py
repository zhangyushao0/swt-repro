"""Audit how each A2 case spent its model calls, using saved traces only."""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from scoring.trajectories import action_signature

ROOT = Path(__file__).resolve().parents[1]


def diagnose(row, trace):
    successful = Counter()
    invalid = 0
    premature_runs = 0
    writes = 0
    current_patch = ""
    tested = {}
    explicit_submit = False
    for step in trace:
        action = step["action"]
        if step.get("status") == "invalid":
            invalid += 1
            premature_runs += action == "run_test" and "before running" in str(step["output"])
            continue
        if action == "write_test":
            writes += 1
            current_patch = step["input"]
        if action == "run_test" and step.get("status") in {"pass", "fail", "error", "timeout", "no_tests", "not_applied"}:
            tested[step["input"]] = step["status"]
        if action in {"search", "view_file", "write_test", "run_test", "checker"}:
            successful[action_signature(step)] += 1
        if action == "submit":
            explicit_submit = True
    duplicate_runs = sum(count - 1 for (action, _), count in successful.items() if action == "run_test")
    duplicates = sum(count - 1 for count in successful.values())
    submitted = bool(row["model_patch"])
    usable = any(status == "fail" for status in tested.values())
    return {
        "instance_id": row["instance_id"], "model_calls": row["meta"]["steps"],
        "duplicate_actions": duplicates, "duplicate_runs": duplicate_runs,
        "invalid_actions": invalid, "run_before_write": premature_runs,
        "writes": writes, "tested_candidates": len(tested),
        "final_candidate_unrun": bool(current_patch) and current_patch not in tested,
        "tested_failing_candidate_available": usable,
        "nonempty_output": submitted, "explicit_submit": explicit_submit,
        "call_cap_reached": row["meta"]["steps"] >= row["meta"]["max_steps"],
        "generation_error": bool(row["meta"].get("generation_error")),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="CSV diagnostic table")
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.predictions.read_text().splitlines() if line.strip()]
    findings = [
        diagnose(row, json.loads((ROOT / row["meta"]["trajectory_path"]).read_text()))
        for row in rows
    ]
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(findings[0]))
        writer.writeheader()
        writer.writerows(findings)
    print(json.dumps({
        "issues": len(findings),
        "nonempty_outputs": sum(r["nonempty_output"] for r in findings),
        "duplicate_actions": sum(r["duplicate_actions"] for r in findings),
        "duplicate_runs": sum(r["duplicate_runs"] for r in findings),
        "invalid_actions": sum(r["invalid_actions"] for r in findings),
        "run_before_write": sum(r["run_before_write"] for r in findings),
        "empty_with_tested_failure": sum(not r["nonempty_output"] and r["tested_failing_candidate_available"] for r in findings),
        "unrun_final_candidates": sum(r["final_candidate_unrun"] for r in findings),
    }, indent=2))


if __name__ == "__main__":
    main()
