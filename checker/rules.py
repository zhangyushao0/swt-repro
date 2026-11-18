"""Rule-based checker. Uses only the issue text, the test patch and the buggy run.

assess(case) returns a score in [0, 1]: how likely the test is a FALSE reproduction
(it fails on buggy code, but not because of the reported bug). Some findings are "hard":
they decide the case on their own (for example the test did not even run), so the LLM
judge is skipped for them.

The weights below are a first guess. Tune them on dev checker data, never on test.
"""
import builtins
import keyword
import re

FAIL_STATUSES = {"fail", "error", "timeout"}
SETUP_KINDS = {"syntax", "import", "collection", "setup", "timeout"}

# Exceptions that almost always mean the test itself is broken.
TEST_BUG_EXCEPTIONS = {"NameError", "UnboundLocalError", "FixtureLookupError"}

# Messages a test framework prints when the test itself is set up wrongly.
FRAMEWORK_MISUSE = [
    r"Database queries to '\w+' are not allowed in SimpleTestCase",
    r"Apps aren't loaded yet",
    r"fixture '\w+' not found",  # pytest prints this without the FixtureLookupError name
]

BASE_SCORE = 0.4
NO_OVERLAP = 0.3          # test shares no identifier with the issue
STRONG_OVERLAP = -0.1     # test uses two or more identifiers from the issue
ISSUE_EXCEPTION = -0.25   # the test raises an exception type the issue mentions
API_MISMATCH = 0.2        # missing attribute / wrong call signature, not mentioned in the issue
THIRD_PARTY_CRASH = 0.3   # the exception is raised inside an installed package (environment)
SETUP_CRASH = 0.3         # the exception comes from the test's own setUp code

# pytest crash location ("path:line: ExcType") or the last traceback frame, inside site-packages.
THIRD_PARTY_LOCATION = re.compile(r"^\S*(site|dist)-packages/\S+:\d+: [A-Z]\w*$", re.MULTILINE)
TRACEBACK_FRAME = re.compile(r'^\s*File "([^"]+)", line \d+, in (\w+)', re.MULTILINE)
SETUP_FUNCTIONS = {"setUp", "setUpClass", "setUpTestData", "setup_method", "setup_class"}

CODE_BLOCK = re.compile(r"```.*?```", re.DOTALL)
CODE_SPAN = re.compile(r"`([^`\n]+)`")
DOTTED = re.compile(r"\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+")
CALL = re.compile(r"\b([A-Za-z_]\w*)\s*\(")
CAMEL = re.compile(r"\b[A-Z][a-z0-9]+(?:[A-Z][a-z0-9]*)+\b")
SNAKE = re.compile(r"\b[a-z0-9]+(?:_[a-z0-9]+)+\b")
WORD = re.compile(r"[A-Za-z_]\w*")
EXCEPTION = re.compile(r"\b([A-Z]\w*(?:Error|Exception|Exit|Interrupt))\b")

CONSTANT_FAILURE = [
    r"^\s*assert\s+(False|0|None)\s*(,|$)",
    r"\.assertTrue\(\s*(False|0|None)\s*[,)]",
    r"\.assertFalse\(\s*True\s*[,)]",
    r"^\s*raise\s+AssertionError\b",
]
API_MISMATCH_PATTERNS = [
    r"AttributeError: (module|type object) .* has no attribute",
    r"TypeError: .*(unexpected keyword argument|positional arguments? but \d+ (were|was) given"
    r"|missing \d+ required positional argument)",
]

STOP_WORDS = {w.lower() for w in set(keyword.kwlist) | set(dir(builtins)) | {
    "self", "cls", "test", "tests", "assert", "args", "kwargs", "python", "import", "from",
    "true", "false", "none", "error", "result", "value", "values", "expected", "actual",
    "traceback", "file", "line", "most", "recent", "call", "last", "the", "and", "for",
    "this", "that", "with", "not", "but", "should", "would", "when", "def", "class",
}}


def added_lines(patch):
    """The lines a unified diff adds (the test code the model wrote)."""
    return "\n".join(line[1:] for line in (patch or "").splitlines()
                     if line.startswith("+") and not line.startswith("+++"))


def _keep(name):
    return len(name) >= 3 and name.lower() not in STOP_WORDS and not name.isdigit()


def issue_identifiers(text):
    """Code-like names in the issue: code spans and blocks, dotted names, calls, CamelCase, snake_case."""
    text = text or ""
    names = set()
    for block in CODE_BLOCK.findall(text) + CODE_SPAN.findall(text):
        names |= set(WORD.findall(block))
    for dotted in DOTTED.findall(text):
        names |= set(dotted.split("."))
    names |= set(CALL.findall(text)) | set(CAMEL.findall(text)) | set(SNAKE.findall(text))
    return {n for n in names if _keep(n)}


def test_identifiers(code):
    return {n for n in WORD.findall(code or "") if _keep(n)}


def log_exceptions(log):
    """Exception type names that appear in the buggy log, except AssertionError."""
    return {e for e in EXCEPTION.findall(log or "") if e != "AssertionError"}


def has_constant_failure(code):
    return any(re.search(p, code, flags=re.MULTILINE) for p in CONSTANT_FAILURE)


def crashes_in_third_party(log):
    """The failure is raised inside an installed package rather than the project or the test."""
    if THIRD_PARTY_LOCATION.search(log):
        return True
    frames = TRACEBACK_FRAME.findall(log)
    return bool(frames) and re.search(r"(site|dist)-packages/", frames[-1][0]) is not None


def crashes_in_setup(log):
    """A traceback passes through the test's setUp/fixture-style method."""
    return any(func in SETUP_FUNCTIONS for _, func in TRACEBACK_FRAME.findall(log))


def assess(case):
    """Return {"score", "hard", "findings"} for one case (see module docstring)."""
    status = case.get("buggy_status")
    kind = case.get("buggy_failure_kind")
    issue = case.get("problem_statement") or ""
    log = case.get("buggy_log") or ""
    code = added_lines(case.get("model_patch"))

    def hard(score, finding):
        return {"score": score, "hard": True, "findings": [finding]}

    if not code.strip():
        return hard(1.0, "empty test patch")
    if status not in FAIL_STATUSES:
        return hard(1.0, f"test does not fail on buggy code (status {status})")
    if status in ("error", "timeout") or kind in SETUP_KINDS:
        return hard(0.95, f"test did not run properly ({status}, {kind}): an import, setup "
                          "or collection problem is not evidence of the bug")
    if has_constant_failure(code):
        return hard(0.9, "test contains an assertion that fails unconditionally")
    exceptions = log_exceptions(log)
    test_bugs = exceptions & TEST_BUG_EXCEPTIONS
    if test_bugs:
        return hard(0.9, f"failure is a bug in the test itself ({', '.join(sorted(test_bugs))})")
    if any(re.search(p, log) for p in FRAMEWORK_MISUSE):
        return hard(0.9, "the test framework reports that the test is set up wrongly")

    score = BASE_SCORE
    findings = []
    issue_ids = issue_identifiers(issue)
    overlap = issue_ids & test_identifiers(code)
    if issue_ids and not overlap:
        score += NO_OVERLAP
        findings.append("test uses none of the code names mentioned in the issue")
    elif len(overlap) >= 2:
        score += STRONG_OVERLAP
        findings.append(f"test uses names from the issue: {', '.join(sorted(overlap)[:6])}")

    in_issue = {e for e in exceptions if e in issue}
    if in_issue:
        score += ISSUE_EXCEPTION
        findings.append(f"test raises {', '.join(sorted(in_issue))}, which the issue mentions")
    elif any(re.search(p, log) for p in API_MISMATCH_PATTERNS):
        score += API_MISMATCH
        findings.append("failure looks like calling an API that does not exist at the buggy "
                        "commit (missing attribute or wrong signature)")
    if not in_issue and crashes_in_third_party(log):
        score += THIRD_PARTY_CRASH
        findings.append("the error is raised inside an installed third-party package, which "
                        "points to an environment problem rather than the project's bug")
    if crashes_in_setup(log):
        score += SETUP_CRASH
        findings.append("the error happens in the test's setup code, before the reported "
                        "behaviour is exercised")
    if not findings:
        findings.append("no strong signal either way")
    return {"score": round(min(0.98, max(0.02, score)), 3), "hard": False, "findings": findings}
