"""Check a predictions file before handing it over for evaluation.

Uses only the Python standard library, so it runs anywhere (no Docker, no SWT-bench).

Usage:
    python harness/check_predictions.py results/predictions/B0_run1.jsonl --split m3

Exit code 0 means the file is ready to hand over. Errors must be fixed; warnings are
worth a look but do not block evaluation.
"""
import argparse
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ["instance_id", "model_name_or_path", "model_patch"]
META_NUMBERS = ["prompt_tokens", "completion_tokens", "cost_usd", "wall_time_s", "steps"]
NAME_PATTERN = re.compile(r"^(?P<condition>[A-Za-z0-9]+)_run(?P<run>\d+)\.jsonl$")


def patch_files(patch):
    """Paths changed by a unified diff (new path for each `diff --git a/x b/y`)."""
    return re.findall(r"^diff --git a/\S+ b/(\S+)", patch, flags=re.MULTILINE)


def looks_like_test_file(path):
    name = path.rsplit("/", 1)[-1]
    return path.endswith(".py") and ("test" in name or "/tests/" in "/" + path)


def check(path, split):
    errors, warnings = [], []
    path = Path(path)

    match = NAME_PATTERN.match(path.name)
    condition = match.group("condition") if match else None
    if not match:
        errors.append(f"file name should look like <condition>_run<k>.jsonl, e.g. B0_run1.jsonl (got {path.name})")

    task_file = REPO_ROOT / "data" / "tasks" / f"{split}.jsonl"
    expected = [json.loads(line)["instance_id"] for line in open(task_file) if line.strip()]

    rows = []
    for n, line in enumerate(open(path), start=1):
        if not line.strip():
            continue
        try:
            rows.append((n, json.loads(line)))
        except json.JSONDecodeError as e:
            errors.append(f"line {n}: not valid JSON ({e})")

    seen = set()
    for n, row in rows:
        where = f"line {n} ({row.get('instance_id', '?')})"
        for key in REQUIRED:
            if key not in row:
                errors.append(f"{where}: missing field '{key}'")
        iid = row.get("instance_id")
        if iid in seen:
            errors.append(f"{where}: duplicate instance_id")
        seen.add(iid)
        if iid is not None and iid not in expected:
            errors.append(f"{where}: instance_id is not in the {split} split")
        if condition and row.get("model_name_or_path") != condition:
            errors.append(f"{where}: model_name_or_path should be '{condition}' to match the file name")

        patch = row.get("model_patch")
        if patch is None:
            continue
        if not isinstance(patch, str):
            errors.append(f"{where}: model_patch must be a string")
            continue
        if patch.strip() == "":
            warnings.append(f"{where}: empty model_patch (counted as 'no test')")
        else:
            files = patch_files(patch)
            if not patch.lstrip().startswith("diff --git ") or not files:
                errors.append(f"{where}: model_patch must be a git diff starting with 'diff --git a/... b/...'")
            if "--- " not in patch or "+++ " not in patch or "@@" not in patch:
                errors.append(f"{where}: model_patch is missing ---/+++/@@ lines (not a complete diff)")
            if not patch.endswith("\n"):
                warnings.append(f"{where}: model_patch should end with a newline")
            for f in files:
                if not looks_like_test_file(f):
                    warnings.append(f"{where}: '{f}' does not look like a test file; "
                                    "only test files should be changed")

        meta = row.get("meta")
        if not isinstance(meta, dict):
            warnings.append(f"{where}: no 'meta' object (cost tables will be empty)")
        else:
            for key in META_NUMBERS:
                if not isinstance(meta.get(key), (int, float)):
                    warnings.append(f"{where}: meta.{key} missing or not a number")
            traj = meta.get("trajectory_path")
            if traj and not (REPO_ROOT / traj).exists():
                warnings.append(f"{where}: trajectory file {traj} not found")

    missing = [iid for iid in expected if iid not in seen]
    if missing:
        errors.append(f"{len(missing)} instances of the {split} split have no line: {', '.join(missing)}. "
                      "Write a line with an empty model_patch if the agent gave up.")
    return rows, errors, warnings


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("predictions")
    parser.add_argument("--split", default="m3", help="m3, dev or test")
    args = parser.parse_args()

    rows, errors, warnings = check(args.predictions, args.split)
    for w in warnings:
        print(f"WARNING  {w}")
    for e in errors:
        print(f"ERROR    {e}")
    print(f"\n{len(rows)} predictions, {len(errors)} errors, {len(warnings)} warnings")
    if errors:
        print("Fix the errors before handing the file over.")
        sys.exit(1)
    print("OK: ready to hand over.")


if __name__ == "__main__":
    main()
