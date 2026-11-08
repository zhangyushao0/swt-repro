"""Turn raw SWT-bench test logs into our per-run status and a first-guess failure kind.

Statuses (see schemas/eval_result.md):
    pass         every model test passed
    fail         at least one model test failed (assertion or exception inside the test)
    error        the tests could not run properly: collection, import, syntax or setup error
    timeout      the test command timed out
    no_tests     the patch applied but no test from it was run
    not_applied  the test patch did not apply
    harness_error  our harness or Docker failed; not the model's fault

The failure kind is a heuristic from the log text. It is a starting point for the
manual taxonomy (a)-(e), not the taxonomy itself.
"""
import re
from pathlib import Path

from harness import common  # noqa: F401  (puts SWT-bench on sys.path)
from src.constants import APPLY_PATCH_FAIL, TESTS_TIMEOUT
from src.log_parsers import MAP_REPO_TO_PARSER

PASSED = "PASSED"
FAILED = "FAILED"
ERROR = "ERROR"

# Order matters: the first pattern that matches wins.
FAILURE_KIND_PATTERNS = [
    ("syntax", [r"\bSyntaxError\b", r"\bIndentationError\b"]),
    ("import", [r"\bModuleNotFoundError\b", r"\bImportError\b", r"cannot import name"]),
    ("collection", [r"ERROR collecting", r"errors? during collection", r"unittest\.loader\._FailedTest",
                    r"no tests ran", r"file or directory not found"]),
    ("setup", [r"ERROR at setup of", r"ERROR at teardown of", r"fixture '.*' not found",
               r"ImproperlyConfigured", r"OperationalError", r"settings are not configured",
               r"AppRegistryNotReady"]),
    # pytest with --tb=no truncates the summary line, e.g. "FAILED t.py::test_x - Asser..."
    ("assertion", [r"\bAssertionError\b", r"^E\s+assert ", r"\bassert\w*\(.*\) failed",
                   r"^FAILED \S+ - Asser"]),
]


# Signs that the test file crashed before any test result was reported.
# (sympy prints a SyntaxError without a "Traceback" line.)
CRASH_PATTERN = (r"Traceback \(most recent call last\)|\bSyntaxError\b|\bIndentationError\b"
                 r"|Failed to import|ERROR collecting|errors? during collection|\b[1-9]\d* exceptions?\b")


def read_text(path):
    path = Path(path)
    if not path.exists():
        return None
    return path.read_text(errors="replace")


def test_section(log_text):
    """Return only the part of the log produced by the test command.

    The eval script prints the repo state and applies patches first, then runs the
    tests, then resets the repo with `git checkout <base_commit>`.
    """
    start = 0
    for marker in ["Checking patch", "Applied patch"]:
        pos = log_text.rfind(marker)
        if pos != -1:
            start = max(start, pos)
    # Skip to the line after the last "Applied patch ... cleanly." line.
    nl = log_text.find("\n", start)
    if nl != -1:
        start = nl + 1
    end = log_text.find("\n+ git checkout ", start)
    if end == -1:
        end = len(log_text)
    return log_text[start:end]


def parse_status_map(log_text, repo):
    """Test name -> PASSED / FAILED / ERROR / SKIPPED, using SWT-bench's per-repo parser."""
    if log_text is None:
        return {}
    return MAP_REPO_TO_PARSER[repo](log_text)


def guess_failure_kind(section):
    for kind, patterns in FAILURE_KIND_PATTERNS:
        for pattern in patterns:
            if re.search(pattern, section, flags=re.MULTILINE):
                return kind
    return "exception"


def model_tests(pred_map, base_map):
    """Tests that come from the model's patch: new tests, or tests whose status changed.

    base_map is the same test files run without the model patch (SWT-bench "base" run).
    If base_map is None we treat every parsed test as a model test.
    """
    if base_map is None:
        return sorted(pred_map)
    tests = []
    for name, status in pred_map.items():
        if name not in base_map or base_map[name] != status:
            tests.append(name)
    return sorted(tests)


def classify_run(log_text, repo, base_map=None, timed_out=False, test_names=None):
    """Classify one execution of a model test patch.

    test_names: if given, these are the model tests (use the same set for the buggy and
    the fixed run). Otherwise they are derived from base_map with model_tests().

    Returns a dict: status, failure_kind, tests (name -> status for model tests).
    """
    if timed_out or (log_text is not None and TESTS_TIMEOUT in log_text):
        return {"status": "timeout", "failure_kind": "timeout", "tests": {}}
    if log_text is None:
        return {"status": "harness_error", "failure_kind": None, "tests": {}}
    # Same rule as SWT-bench: `git apply -v` prints "Applied patch <file> cleanly." on success.
    if (APPLY_PATCH_FAIL in log_text or "error: patch failed" in log_text
            or "error: corrupt patch" in log_text or "applied patch" not in log_text.lower()):
        return {"status": "not_applied", "failure_kind": None, "tests": {}}

    section = test_section(log_text)
    status_map = parse_status_map(section, repo)
    names = test_names if test_names is not None else model_tests(status_map, base_map)
    tests = {name: status_map[name] for name in names if name in status_map}

    statuses = set(tests.values())
    failure_kind = None
    if FAILED in statuses or ERROR in statuses:
        # Frameworks disagree on FAILED vs ERROR (Django reports any exception inside a
        # test as ERROR), so the log text decides whether the test ran or crashed early.
        failure_kind = guess_failure_kind(section)
        if failure_kind in ("syntax", "import", "collection", "setup"):
            status = "error"
        else:
            status = "fail"
    elif PASSED in statuses:
        status = "pass"
    elif re.search(CRASH_PATTERN, section, flags=re.MULTILINE):
        # Nothing was parsed but something crashed, e.g. the test module did not import.
        status = "error"
        failure_kind = guess_failure_kind(section)
        if failure_kind in ("assertion", "exception"):
            failure_kind = "collection"
    else:
        status = "no_tests"
    return {"status": status, "failure_kind": failure_kind, "tests": tests}
