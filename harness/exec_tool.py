"""Buggy-only execution tool for agents (A2, A3).

Runs a candidate test patch on the ORIGINAL (buggy) code, in the same Docker image and
with the same test command that the evaluation uses for its buggy run. The developer
fix is never applied here, so agents cannot learn anything from it.

Python use:
    from harness.exec_tool import run_test
    out = run_test("django__django-11099", test_patch)
    out["status"], out["failure_kind"], out["log"]

Command line (for manual checks):
    python -m harness.exec_tool django__django-11099 my_test.diff
"""
import argparse
import json
import os
import time
import uuid
from pathlib import Path

from harness.common import SWT_BENCH_DIR, load_instances
from harness.parse_logs import classify_run, test_section
from src.run_evaluation import run_eval_exec_spec
from src.test_spec import make_test_spec
from src.utils import get_test_directives

TOOL_LOG_DIR = SWT_BENCH_DIR / "exec_tool_logs"

_instances = None


def _get_instance(instance_id):
    global _instances
    if _instances is None:
        _instances = load_instances()
    return _instances[instance_id]


_TRACEBACK_CLASSES = {}


def _with_tracebacks(spec_class):
    """A subclass of the exec spec whose test command prints short tracebacks.

    SWT-bench runs pytest-based repos with --tb=no, so a failing test only shows
    "FAILED test_x". The scored evaluation keeps that command; only this buggy-only
    tool switches to --tb=short. Django and sympy print tracebacks anyway.
    """
    if spec_class not in _TRACEBACK_CLASSES:
        class TracebackSpec(spec_class):
            @property
            def test_command(self):
                return spec_class.test_command.fget(self).replace("--tb=no", "--tb=short")
        _TRACEBACK_CLASSES[spec_class] = TracebackSpec
    return _TRACEBACK_CLASSES[spec_class]


def hides_tracebacks(instance_id):
    """True if the scored test command for this instance runs pytest with --tb=no."""
    spec = make_test_spec(_get_instance(instance_id)).exec_spec
    spec.compute_coverage = False
    spec.test_directives = []
    return "--tb=no" in spec.test_command


def run_test(instance_id, test_patch, timeout=300, max_log_chars=6000, tracebacks=True):
    """Apply test_patch to the buggy code, run its test files, and return the result.

    tracebacks=True (default) replaces pytest's --tb=no with --tb=short, so the log shows
    where and why the test failed. Pass/fail status is the same either way.

    Returns a dict with:
        status        pass / fail / error / timeout / no_tests / not_applied / harness_error
        failure_kind  first-guess kind for fail/error, else None
        tests         test name -> status for the tests that were run
        log           the test output (truncated to the last max_log_chars characters)
        duration_s    wall time
        log_path      full log on disk
    """
    instance = _get_instance(instance_id)
    spec = make_test_spec(instance).exec_spec
    if tracebacks:
        spec.__class__ = _with_tracebacks(type(spec))
    spec.timeout = timeout
    spec.run_id = "exec_tool"
    spec.rm_image = False
    spec.force_rebuild = False
    spec.compute_coverage = False
    spec.patch_id = uuid.uuid4().hex[:12]
    spec.test_directives = get_test_directives(test_patch, spec.repo)
    # Only the candidate test. No developer code patch.
    spec.patch_list = [test_patch]

    log_dir = TOOL_LOG_DIR / instance_id / spec.patch_id
    start = time.time()
    old_cwd = os.getcwd()
    os.chdir(SWT_BENCH_DIR)  # SWT-bench uses relative paths for image build logs
    error = None
    try:
        _, output_path = run_eval_exec_spec(spec, test_patch, log_dir)
    except Exception as e:  # the harness raises on Docker problems and timeouts
        output_path = None
        error = str(e)
    finally:
        os.chdir(old_cwd)
    duration = time.time() - start

    text = None
    if output_path is not None and Path(output_path).exists():
        text = Path(output_path).read_text(errors="replace")
    is_timeout = error is not None and "timed out" in error
    result = classify_run(text, spec.repo, base_map=None, timed_out=is_timeout)

    if text is not None:
        log = test_section(text)
    else:
        log = error or ""
    if len(log) > max_log_chars:
        log = "...(truncated)...\n" + log[-max_log_chars:]
    result.update({
        "log": log,
        "duration_s": round(duration, 1),
        "log_path": str(log_dir / "test_output.txt"),
    })
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("instance_id")
    parser.add_argument("patch_file", help="unified diff with the test to run")
    parser.add_argument("--timeout", type=int, default=300)
    parser.add_argument("--no_tracebacks", action="store_true",
                        help="keep pytest's --tb=no exactly as in the scored evaluation")
    args = parser.parse_args()

    patch = Path(args.patch_file).read_text()
    out = run_test(args.instance_id, patch, timeout=args.timeout,
                   tracebacks=not args.no_tracebacks)
    log = out.pop("log")
    print(json.dumps(out, indent=2))
    print("----- log -----")
    print(log)


if __name__ == "__main__":
    main()
