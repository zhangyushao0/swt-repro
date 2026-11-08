"""Evaluate a predictions file with the official SWT-bench harness, rerun it several
times, and write one result per instance in our own format (schemas/eval_result.md).

Usage (from the repo root, inside WSL/Linux):
    PY=~/swt-bench/.venv/bin/python
    $PY -m harness.run_eval --predictions results/predictions/B0_run1.jsonl --condition B0 --run 1
    $PY -m harness.run_eval --predictions results/predictions/gold.jsonl --condition gold --run 1 --split dev

Output:
    results/eval/<condition>_run<run>/<instance_id>.json   one file per instance
    results/eval/<condition>_run<run>/summary.jsonl        all instances, used by scoring
    results/logs/<condition>_run<run>/rep<k>/<instance_id>/{buggy,fixed}.txt   copied raw logs

How a single rep works: SWT-bench runs the model test patch on the buggy code
("pred_pre") and on the code with the developer fix ("pred_post"). It also runs the same
test files without the model patch ("base") and the developer's own tests ("gold"); those
two are cached across reps because they do not depend on the model.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

from harness.common import (
    DATASET_NAME, RESULTS_DIR, SWT_BENCH_DIR, SWT_LOG_DIR, SWT_PYTHON,
    load_instances, read_jsonl, read_split, write_jsonl,
)
from harness.parse_logs import classify_run, model_tests, parse_status_map, read_text, test_section
from src.run_evaluation import test_directive_id
from src.utils import get_test_directives

# A test "fails" on buggy code if it does not pass, for any reason (the naive signal).
FAIL_STATUSES = {"fail", "error", "timeout"}


def run_swtbench(pred_file, run_id, instance_ids, max_workers, timeout, log_file):
    """Call the SWT-bench command line for one rep. Raw logs stay in SWT_BENCH_DIR."""
    cmd = [
        str(SWT_PYTHON), "-m", "src.main",
        "--dataset_name", DATASET_NAME,
        "--filter_swt",
        "--predictions_path", str(Path(pred_file).resolve()),
        "--max_workers", str(max_workers),
        "--run_id", run_id,
        "--compute_coverage", "False",
        # Keep instance images so the 3 reps and later conditions do not rebuild them.
        "--cache_level", "instance",
        "--timeout", str(timeout),
        "--instance_ids", *instance_ids,
    ]
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with open(log_file, "w") as f:
        print(f"  running SWT-bench run_id={run_id} on {len(instance_ids)} instances "
              f"(log: {log_file})", flush=True)
        start = time.time()
        subprocess.run(cmd, cwd=SWT_BENCH_DIR, stdout=f, stderr=subprocess.STDOUT, check=False)
        print(f"  done in {time.time() - start:.0f}s", flush=True)


def swt_paths(run_id, condition, instance, model_patch):
    """Where SWT-bench wrote the logs for one instance in one rep."""
    iid = instance["instance_id"]
    patch_id = condition.replace("/", "__")
    directive = test_directive_id(get_test_directives(model_patch, instance["repo"]))
    return {
        "buggy": SWT_LOG_DIR / run_id / f"pred_pre__{patch_id}" / iid / "test_output.txt",
        "fixed": SWT_LOG_DIR / run_id / f"pred_post__{patch_id}" / iid / "test_output.txt",
        "buggy_run_log": SWT_LOG_DIR / run_id / f"pred_pre__{patch_id}" / iid / "run_instance.log",
        "fixed_run_log": SWT_LOG_DIR / run_id / f"pred_post__{patch_id}" / iid / "run_instance.log",
        "report": SWT_LOG_DIR / run_id / patch_id / iid / "report.json",
        "base_buggy": SWT_LOG_DIR / "base_pre" / iid / directive / "test_output.txt",
        "base_fixed": SWT_LOG_DIR / "base_post" / iid / directive / "test_output.txt",
    }


def timed_out(run_log_path):
    text = read_text(run_log_path)
    return text is not None and "timed out after" in text


def collect_rep(run_id, condition, instance, model_patch, rep_log_dir):
    """Read the logs of one rep and classify the buggy and fixed runs."""
    repo = instance["repo"]
    paths = swt_paths(run_id, condition, instance, model_patch)

    texts = {side: read_text(paths[side]) for side in ["buggy", "fixed"]}

    # Model tests = tests that are new or behave differently from the base run on EITHER
    # side. The same set is used for both sides; otherwise an edited existing test that
    # passes after the fix (like before the edit) would vanish from the fixed side.
    names = set()
    base_missing = False
    for side in ["buggy", "fixed"]:
        base_text = read_text(paths["base_" + side])
        base_missing = base_missing or base_text is None
        base_map = parse_status_map(test_section(base_text), repo) if base_text else None
        if texts[side] is not None:
            pred_map = parse_status_map(test_section(texts[side]), repo)
            names |= set(model_tests(pred_map, base_map))
    names = sorted(names)

    result = {}
    for side in ["buggy", "fixed"]:
        text = texts[side]
        run = classify_run(text, repo, timed_out=timed_out(paths[side + "_run_log"]), test_names=names)
        log_copy = None
        if text is not None:
            log_copy = rep_log_dir / f"{side}.txt"
            log_copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(paths[side], log_copy)
            log_copy = str(log_copy.relative_to(RESULTS_DIR.parent))
        run["log_path"] = log_copy
        result[side] = run

    official = {"resolved": False, "added_f2p": 0, "report_found": False}
    if paths["report"].exists():
        report = json.loads(paths["report"].read_text())[instance["instance_id"]]
        official = {
            "resolved": bool(report.get("resolved", False)),
            "added_f2p": report.get("added_f2p", 0),
            "patch_applied": bool(report.get("patch_successfully_applied", False)),
            "report_found": True,
        }
    result["official"] = official
    # Without the base run we cannot tell model tests from existing ones, and SWT-bench's
    # own verdict is unreliable too (it compares against an empty base).
    result["base_missing"] = base_missing
    return result


def summarize(instance_id, condition, run, model_patch, reps):
    """Combine the reps of one instance into the final record."""
    record = {
        "instance_id": instance_id,
        "condition": condition,
        "run": run,
        "patch_empty": not model_patch.strip(),
        "buggy": [r["buggy"] for r in reps],
        "fixed": [r["fixed"] for r in reps],
        "official": [r["official"] for r in reps],
    }
    if record["patch_empty"]:
        record.update({"patch_applied": False, "fails": False, "reproduces": False,
                       "flaky": False, "harness_error": False})
        return record

    buggy_status = [r["buggy"]["status"] for r in reps]
    fixed_status = [r["fixed"]["status"] for r in reps]
    resolved = [r["official"]["resolved"] for r in reps]

    # A missing SWT-bench report means the run did not finish (Docker down, crash, ...).
    # Do not silently count it as "not reproduced".
    record["harness_error"] = (any(s == "harness_error" for s in buggy_status + fixed_status)
                               or not all(r["official"].get("report_found", False) for r in reps)
                               or any(r.get("base_missing", False) for r in reps))
    record["patch_applied"] = all(s != "not_applied" for s in buggy_status)
    # Strict definitions: the outcome must hold in every rep.
    record["fails"] = all(s in FAIL_STATUSES for s in buggy_status)
    record["reproduces"] = all(resolved)
    record["flaky"] = (len(set(buggy_status)) > 1 or len(set(fixed_status)) > 1
                       or len(set(resolved)) > 1)
    return record


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--predictions", required=True, help="JSONL in schemas/prediction.md format")
    parser.add_argument("--condition", required=True, help="B0, A1, A2, A3, gold, ...")
    parser.add_argument("--run", type=int, default=1, help="generation run number")
    parser.add_argument("--reps", type=int, default=3, help="evaluation reruns for flakiness")
    parser.add_argument("--split", default=None,
                        help="only evaluate instances in data/splits/<split>.txt (m3, dev, test)")
    parser.add_argument("--instance_ids", nargs="*", default=None)
    parser.add_argument("--max_workers", type=int, default=4)
    parser.add_argument("--timeout", type=int, default=900, help="seconds per test run")
    parser.add_argument("--collect_only", action="store_true",
                        help="do not run SWT-bench again, only re-read existing logs")
    args = parser.parse_args()

    instances = load_instances()
    preds = read_jsonl(args.predictions)
    wanted = None
    if args.split:
        wanted = set(read_split(args.split))
    if args.instance_ids:
        wanted = set(args.instance_ids) if wanted is None else wanted & set(args.instance_ids)
    if wanted is not None:
        preds = [p for p in preds if p["instance_id"] in wanted]
    unknown = [p["instance_id"] for p in preds if p["instance_id"] not in instances]
    if unknown:
        sys.exit(f"Unknown instance ids: {unknown}")

    name = f"{args.condition}_run{args.run}"
    eval_dir = RESULTS_DIR / "eval" / name
    log_root = RESULTS_DIR / "logs" / name
    eval_dir.mkdir(parents=True, exist_ok=True)

    # SWT-bench only needs these three fields; model_name_or_path names the log folders.
    swt_preds = [{"instance_id": p["instance_id"], "model_name_or_path": args.condition,
                  "model_patch": p.get("model_patch") or ""} for p in preds]
    non_empty = [p for p in swt_preds if p["model_patch"].strip()]
    pred_file = eval_dir / "swtbench_predictions.jsonl"
    write_jsonl(pred_file, swt_preds)
    print(f"{name}: {len(swt_preds)} predictions, {len(swt_preds) - len(non_empty)} empty")

    for rep in range(1, args.reps + 1):
        run_id = f"{name}_rep{rep}"
        if not args.collect_only and non_empty:
            run_swtbench(pred_file, run_id, [p["instance_id"] for p in non_empty],
                         args.max_workers, args.timeout, log_root / f"swtbench_rep{rep}.log")

    summary = []
    for pred in swt_preds:
        iid = pred["instance_id"]
        reps = []
        for rep in range(1, args.reps + 1):
            if pred["model_patch"].strip():
                reps.append(collect_rep(f"{name}_rep{rep}", args.condition, instances[iid],
                                        pred["model_patch"], log_root / f"rep{rep}" / iid))
        record = summarize(iid, args.condition, args.run, pred["model_patch"], reps)
        (eval_dir / f"{iid}.json").write_text(json.dumps(record, indent=2))
        summary.append(record)
    write_jsonl(eval_dir / "summary.jsonl", summary)

    n = len(summary)
    n_fail = sum(r["fails"] for r in summary)
    n_repro = sum(r["reproduces"] for r in summary)
    n_err = sum(r.get("harness_error", False) for r in summary)
    print(f"{name}: n={n} fails={n_fail} reproduces={n_repro} "
          f"flaky={sum(r['flaky'] for r in summary)} harness_errors={n_err}")
    print(f"results: {eval_dir}")


if __name__ == "__main__":
    main()
