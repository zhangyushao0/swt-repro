"""Export the task inputs that agents are allowed to see.

The SWT-bench dataset also contains the developer's fix and the developer's tests.
Those are the answer key and must never reach an agent or the checker. This script
writes only the safe fields to data/tasks/<split>.jsonl, which is committed to git, so
agent code can read tasks without installing SWT-bench.

Usage:
    python -m harness.tasks            # writes data/tasks/{m3,dev,test}.jsonl
"""
import json

from harness.common import DATA_DIR, SPLITS_DIR, load_instances, read_split

# Everything an agent may use. Not included on purpose:
#   golden_code_patch, golden_test_patch, FAIL_TO_PASS, PASS_TO_PASS (answer key)
#   hints_text (issue comments; some of them describe the fix)
SAFE_FIELDS = ["instance_id", "repo", "base_commit", "version", "created_at", "problem_statement"]


def main():
    instances = load_instances()
    out_dir = DATA_DIR / "tasks"
    out_dir.mkdir(parents=True, exist_ok=True)
    for split_file in sorted(SPLITS_DIR.glob("*.txt")):
        split = split_file.stem
        rows = []
        for iid in read_split(split):
            inst = instances[iid]
            row = {key: inst[key] for key in SAFE_FIELDS}
            row["repo_url"] = f"https://github.com/{inst['repo']}.git"
            rows.append(row)
        path = out_dir / f"{split}.jsonl"
        with open(path, "w") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
        print(f"wrote {len(rows)} tasks to {path}")


if __name__ == "__main__":
    main()
