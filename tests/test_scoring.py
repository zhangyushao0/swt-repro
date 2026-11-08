"""Unit tests that do not need Docker. Run with:  $PY -m pytest tests -q"""
from harness.make_splits import allocate
from harness.parse_logs import classify_run, guess_failure_kind, model_tests
from harness.run_eval import summarize
from scoring.score import bootstrap_ci, funnel, mcnemar_exact


def test_allocate_sums_to_total_and_keeps_every_group():
    counts = {"django": 113, "sympy": 71, "flask": 2, "requests": 1}
    alloc = allocate(counts, 20)
    assert sum(alloc.values()) == 20
    assert all(v >= 1 for v in alloc.values())
    assert alloc["django"] > alloc["sympy"] > alloc["flask"]


def test_mcnemar_exact():
    # 6 discordant pairs all in favour of b: p = 2 * 0.5^6
    a = [0] * 6 + [1] * 4
    b = [1] * 6 + [1] * 4
    b_only, a_only, p = mcnemar_exact(a, b)
    assert (b_only, a_only) == (6, 0)
    assert abs(p - 2 * 0.5 ** 6) < 1e-12
    assert mcnemar_exact([1, 0], [1, 0])[2] == 1.0


def test_bootstrap_ci_contains_mean():
    values = [1] * 30 + [0] * 70
    low, high = bootstrap_ci(values, n_boot=2000)
    assert low < 0.3 < high


def test_failure_kind_order():
    assert guess_failure_kind("E   ModuleNotFoundError: No module named 'foo'") == "import"
    assert guess_failure_kind("ERROR collecting tests/test_x.py") == "collection"
    assert guess_failure_kind("E       assert 1 == 2\nAssertionError") == "assertion"
    assert guess_failure_kind("ValueError: bad") == "exception"
    # real pytest --tb=no summary line, truncated by the terminal width
    assert guess_failure_kind("FAILED tests/test_x.py::T::test_y - Asser...") == "assertion"


def test_model_tests_ignores_unchanged_existing_tests():
    pred = {"old_ok": "PASSED", "old_broken": "FAILED", "new": "FAILED"}
    base = {"old_ok": "PASSED", "old_broken": "FAILED"}
    assert model_tests(pred, base) == ["new"]


def test_classify_pytest_log():
    log = ("Applied patch tests/test_x.py cleanly.\n"
           "tests/test_x.py F\n"
           "E       assert 1 == 2\n"
           "FAILED tests/test_x.py::test_bug - assert 1 == 2\n"
           "+ git checkout abc123\n")
    out = classify_run(log, "pytest-dev/pytest", base_map={})
    assert out["status"] == "fail"
    assert out["failure_kind"] == "assertion"
    assert out["tests"] == {"tests/test_x.py::test_bug": "FAILED"}


def test_classify_import_error_is_error():
    log = ("Applied patch tests/test_x.py cleanly.\n"
           "E   ModuleNotFoundError: No module named 'nope'\n"
           "ERROR tests/test_x.py\n"
           "+ git checkout abc123\n")
    out = classify_run(log, "pytest-dev/pytest", base_map={})
    assert out["status"] == "error"
    assert out["failure_kind"] == "import"


def test_classify_sympy_syntax_error_without_traceback():
    # Real sympy bin/test output for a test file with a syntax error.
    log = ("Applied patch sympy/core/tests/test_repro.py cleanly.\n"
           "E\n"
           "  File \"/testbed/sympy/core/tests/test_repro.py\", line 1\n"
           "    def test_bug(:\n"
           "SyntaxError: invalid syntax\n"
           "=========== tests finished: 0 passed, 1 exceptions, in 0.00 seconds ============\n"
           "+ git checkout abc123\n")
    out = classify_run(log, "sympy/sympy", base_map={})
    assert out["status"] == "error"
    assert out["failure_kind"] == "syntax"


def test_classify_patch_not_applied_and_missing_log():
    assert classify_run("error: patch failed: a.py:1", "pytest-dev/pytest")["status"] == "not_applied"
    assert classify_run("+ git apply -v -\nerror: unrecognized input\n", "pytest-dev/pytest")["status"] == "not_applied"
    assert classify_run(None, "pytest-dev/pytest")["status"] == "harness_error"


def _rep(buggy, fixed, resolved, report_found=True):
    return {"buggy": {"status": buggy}, "fixed": {"status": fixed},
            "official": {"resolved": resolved, "report_found": report_found}}


def test_summarize_missing_report_is_harness_error():
    rec = summarize("x", "B0", 1, "diff", [_rep("fail", "pass", False, report_found=False)])
    assert rec["harness_error"]

    rep = _rep("fail", "pass", True)
    rep["base_missing"] = True
    assert summarize("x", "B0", 1, "diff", [rep])["harness_error"]


def test_summarize_requires_all_reps():
    stable = summarize("x", "B0", 1, "diff", [_rep("fail", "pass", True)] * 3)
    assert stable["fails"] and stable["reproduces"] and not stable["flaky"]

    flaky = summarize("x", "B0", 1, "diff",
                      [_rep("fail", "pass", True), _rep("pass", "pass", False), _rep("fail", "pass", True)])
    assert not flaky["fails"] and not flaky["reproduces"] and flaky["flaky"]

    empty = summarize("x", "B0", 1, "", [])
    assert empty["patch_empty"] and not empty["fails"]


def test_funnel_false_repro_rate():
    rows = []
    for fails, repro in [(True, True), (True, False), (True, False), (False, False)]:
        rows.append({"fails": fails, "reproduces": repro, "patch_empty": False,
                     "patch_applied": True, "flaky": False})
    f = funnel(rows)
    assert f["fails"] == 3 and f["reproduces"] == 1
    assert abs(f["false_repro_rate"] - 2 / 3) < 1e-12
