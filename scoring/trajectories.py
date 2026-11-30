"""Summarize agent behavior from a predictions JSONL file."""
import argparse
import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALID_RUNS = {"pass", "fail", "error", "timeout", "no_tests", "not_applied"}
REPAIRABLE = {"error", "timeout", "no_tests", "not_applied"}


def action_signature(step):
    # Legacy traces save only the path for view_file, not its requested start.
    # Different returned windows from the immutable snapshot are distinct reads.
    value = step.get("input")
    if step["action"] == "view_file":
        value = [value, step.get("output")]
    return step["action"], json.dumps(value, sort_keys=True)


def summarize(rows, root=ROOT):
    counts = dict(issues=0, submissions=0, tested_submission=0, repair_opportunities=0,
                  repaired_issues=0, submitted_with_import_or_setup_error=0,
                  loops=0, issues_with_loops=0, repeated_invalid_actions=0, missing_trajectories=0)
    for row in rows:
        counts["issues"] += 1
        patch = row["model_patch"]
        counts["submissions"] += bool(patch)
        path = row.get("meta", {}).get("trajectory_path")
        if not path or not (root / path).is_file():
            counts["missing_trajectories"] += 1
            continue
        trace = json.loads((root / path).read_text())
        runs = [step for step in trace if step["action"] == "run_test" and step.get("status") in VALID_RUNS]
        relevant = [step for step in runs if patch and step["input"] == patch]
        counts["tested_submission"] += bool(relevant)
        if relevant:
            output = relevant[-1].get("output")
            kind = output.get("failure_kind") if isinstance(output, dict) else None
            counts["submitted_with_import_or_setup_error"] += (
                relevant[-1]["status"] == "error" and kind in {"import", "setup"}
            )
        bad_patches = set()
        repaired = False
        for step in runs:
            if step["status"] in REPAIRABLE:
                bad_patches.add(step["input"])
            elif step["status"] in {"pass", "fail"} and bad_patches - {step["input"]}:
                repaired = True
        counts["repair_opportunities"] += bool(bad_patches)
        counts["repaired_issues"] += repaired
        actions = Counter(
            action_signature(step)
            for step in trace if step["action"] in {"search", "view_file", "write_test", "run_test", "checker"}
            and step.get("status") not in {"invalid", "harness_error"}
        )
        loops = sum(n - 1 for n in actions.values())
        counts["loops"] += loops
        counts["issues_with_loops"] += bool(loops)
        invalid = Counter((step["action"], step["output"])
                          for step in trace if step.get("status") == "invalid")
        counts["repeated_invalid_actions"] += sum(n - 1 for n in invalid.values())
    return counts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    rows = [json.loads(line) for line in args.predictions.read_text().splitlines() if line.strip()]
    print(json.dumps(summarize(rows), indent=2))


if __name__ == "__main__":
    main()
