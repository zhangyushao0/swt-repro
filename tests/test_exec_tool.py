"""exec_tool's traceback switch (no Docker needed; skipped without the SWT-bench environment)."""
import unittest

try:
    from harness.exec_tool import _with_tracebacks
except ImportError:  # SWT-bench is not importable outside its venv
    _with_tracebacks = None


class FakeSpec:
    def __init__(self, command):
        self.command = command

    @property
    def test_command(self):
        return self.command


@unittest.skipIf(_with_tracebacks is None, "needs the SWT-bench environment")
class TracebackTests(unittest.TestCase):
    def test_pytest_command_gets_short_tracebacks(self):
        spec = FakeSpec("pytest --no-header -rA --tb=no -p no:cacheprovider tests/test_x.py")
        spec.__class__ = _with_tracebacks(FakeSpec)
        self.assertEqual(spec.test_command,
                         "pytest --no-header -rA --tb=short -p no:cacheprovider tests/test_x.py")
        self.assertIsInstance(spec, FakeSpec)

    def test_other_commands_are_unchanged(self):
        spec = FakeSpec("./tests/runtests.py --verbosity 2 lookup.test_repro")
        spec.__class__ = _with_tracebacks(FakeSpec)
        self.assertEqual(spec.test_command, "./tests/runtests.py --verbosity 2 lookup.test_repro")

    def test_subclass_is_cached(self):
        self.assertIs(_with_tracebacks(FakeSpec), _with_tracebacks(FakeSpec))


if __name__ == "__main__":
    unittest.main()
