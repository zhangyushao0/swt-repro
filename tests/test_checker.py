import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

from checker import rules
from checker.evaluate import auroc, metrics
from checker.integration import review
from checker.judge import ChatClient, JudgeError, parse_verdict

ISSUE = """`separability_matrix` does not compute separability correctly for nested CompoundModels.

```python
from astropy.modeling import models as m
from astropy.modeling.separable import separability_matrix
cm = m.Linear1D(10) & m.Linear1D(5)
separability_matrix(m.Pix2Sky_TAN() & cm)
```
The result says the inputs are not separable. It raises no ValueError, just a wrong matrix."""

GOOD_TEST = """def test_nested_compound_separability():
    cm = m.Linear1D(10) & m.Linear1D(5)
    result = separability_matrix(m.Pix2Sky_TAN() & cm)
    assert result[2, 2] and not result[2, 3]
"""

ASSERTION_LOG = """astropy/modeling/tests/test_repro.py F
    def test_nested_compound_separability():
>       assert result[2, 2] and not result[2, 3]
E       assert (True and not True)
FAILED astropy/modeling/tests/test_repro.py::test_nested_compound_separability - AssertionError
"""


def patch_for(code, path="astropy/modeling/tests/test_repro.py"):
    lines = code.rstrip("\n").split("\n")
    return (f"diff --git a/{path} b/{path}\nnew file mode 100644\n--- /dev/null\n+++ b/{path}\n"
            f"@@ -0,0 +1,{len(lines)} @@\n" + "".join(f"+{l}\n" for l in lines))


def case(**overrides):
    base = {"instance_id": "astropy__astropy-12907", "condition": "B0", "run": 1,
            "repo": "astropy/astropy", "problem_statement": ISSUE,
            "model_patch": patch_for(GOOD_TEST), "buggy_status": "fail",
            "buggy_failure_kind": "assertion", "buggy_log": ASSERTION_LOG}
    base.update(overrides)
    return base


class FakeChat:
    def __init__(self, reply):
        self.reply = reply
        self.messages = None

    def __call__(self, messages, max_tokens):
        self.messages = messages
        if isinstance(self.reply, Exception):
            raise self.reply
        return self.reply, 900, 60


class RuleTests(unittest.TestCase):
    def test_on_topic_assertion_failure_is_accepted(self):
        out = review(case(), mode="rules")
        self.assertIs(out["accept"], True)
        self.assertEqual(out["source"], "rules")

    def test_passing_test_is_rejected(self):
        out = review(case(buggy_status="pass", buggy_failure_kind=None), mode="rules")
        self.assertIs(out["accept"], False)
        self.assertEqual(out["score"], 1.0)

    def test_import_error_is_rejected_without_calling_the_llm(self):
        chat = FakeChat('{"verdict": "reproduces", "confidence": 1}')
        out = review(case(buggy_status="error", buggy_failure_kind="import"), mode="llm", chat=chat)
        self.assertIs(out["accept"], False)
        self.assertIsNone(chat.messages)

    def test_sanity_always_fail_test_is_rejected(self):
        # The same shapes harness/make_sanity_preds.py writes for always_fail.
        for code in ["def test_sanity_check():\n    assert False\n",
                     "class T(unittest.TestCase):\n    def test_x(self):\n        self.assertTrue(False)\n"]:
            out = review(case(model_patch=patch_for(code)), mode="rules")
            self.assertIs(out["accept"], False, code)

    def test_name_error_in_test_is_rejected(self):
        log = ASSERTION_LOG + "E       NameError: name 'separabilty_matrix' is not defined\n"
        self.assertIs(review(case(buggy_log=log, buggy_failure_kind="exception"), mode="rules")["accept"], False)

    def test_off_topic_test_is_flagged(self):
        off_topic = "def test_unrelated():\n    assert sorted([3, 1]) == [3, 1]\n"
        out = review(case(model_patch=patch_for(off_topic)), mode="rules")
        self.assertIs(out["accept"], False)
        self.assertIn("none of the code names", out["reason"])

    def test_exception_mentioned_in_issue_lowers_the_score(self):
        plain = rules.assess(case(buggy_failure_kind="exception", buggy_log="E   KeyError: 'x'\n"))
        matching = rules.assess(case(buggy_failure_kind="exception", buggy_log="E   ValueError: bad\n"))
        self.assertLess(matching["score"], plain["score"])

    def test_crash_inside_third_party_package_is_flagged(self):
        # Seen on seaborn in m3: pandas in the image rejects an option seaborn sets.
        log = ("E           pandas._config.config.OptionError: \"No such keys(s): 'mode.use_inf_as_null'\"\n"
               "/opt/miniconda3/envs/testbed/lib/python3.9/site-packages/pandas/_config/config.py:121: OptionError\n")
        out = review(case(buggy_failure_kind="exception", buggy_log=log), mode="rules")
        self.assertIs(out["accept"], False)
        self.assertIn("third-party", out["reason"])

    def test_crash_in_setup_is_flagged(self):
        # Seen on django in m3: the test's own setUp data violates a NOT NULL constraint.
        log = ('Traceback (most recent call last):\n'
               '  File "/testbed/tests/lookup/test_repro.py", line 10, in setUp\n'
               "    User.objects.create(username='u1', email=None)\n"
               '  File "/testbed/django/db/models/query.py", line 433, in create\n'
               "django.db.utils.IntegrityError: NOT NULL constraint failed: auth_user.email\n")
        out = review(case(buggy_failure_kind="exception", buggy_log=log), mode="rules")
        self.assertIs(out["accept"], False)
        self.assertIn("setup code", out["reason"])

    def test_django_simple_test_case_db_guard_is_rejected(self):
        log = ("AssertionError: Database queries to 'default' are not allowed in SimpleTestCase "
               "subclasses. Either subclass TestCase or TransactionTestCase\n")
        self.assertIs(review(case(buggy_log=log), mode="rules")["accept"], False)

    def test_missing_pytest_fixture_is_rejected(self):
        # Seen on flask in A2_run1: the test asks for a fixture the project does not have.
        log = ("E       fixture 'runner' not found\n"
               ">       available fixtures: app, app_ctx, client\n")
        self.assertIs(review(case(buggy_log=log, buggy_failure_kind="setup"), mode="rules")["accept"], False)
        self.assertIs(review(case(buggy_log=log), mode="rules")["accept"], False)

    def test_project_frames_are_not_third_party(self):
        log = ('Traceback (most recent call last):\n'
               '  File "/testbed/astropy/nddata/mixins/ndarithmetic.py", line 528, in _arithmetic_mask\n'
               "TypeError: unsupported operand type(s) for |: 'int' and 'NoneType'\n")
        self.assertFalse(rules.crashes_in_third_party(log))
        self.assertFalse(rules.crashes_in_setup(log))

    def test_issue_identifiers_skip_builtins_and_keywords(self):
        ids = rules.issue_identifiers(ISSUE)
        self.assertIn("separability_matrix", ids)
        self.assertIn("CompoundModels", ids)
        self.assertNotIn("import", ids)
        self.assertNotIn("ValueError", ids)  # builtin exception names are too generic


class JudgeTests(unittest.TestCase):
    def test_llm_verdict_drives_the_decision(self):
        chat = FakeChat('{"verdict": "false_reproduction", "confidence": 0.9, "reason": "wrong API"}')
        out = review(case(), mode="llm", chat=chat)
        self.assertIs(out["accept"], False)
        self.assertEqual(out["source"], "llm")
        self.assertEqual((out["prompt_tokens"], out["completion_tokens"]), (900, 60))
        self.assertIn("wrong API", out["reason"])

    def test_labels_never_reach_the_prompt(self):
        chat = FakeChat('{"verdict": "reproduces", "confidence": 0.8, "reason": "ok"}')
        leaked = case(label_reproduces="SECRET_LABEL", label_fixed_status="SECRET_FIXED")
        review(leaked, mode="llm", chat=chat)
        prompt = json.dumps(chat.messages)
        self.assertNotIn("SECRET", prompt)
        self.assertIn("separability_matrix", prompt)

    def test_judge_failure_falls_back_to_rules(self):
        out = review(case(), mode="llm", chat=FakeChat(RuntimeError("HTTP 429")))
        self.assertEqual(out["source"], "rules_fallback")
        self.assertIs(type(out["accept"]), bool)

    def test_parse_verdict_handles_fences_and_garbage(self):
        v = parse_verdict('```json\n{"verdict": "reproduces", "confidence": 0.75, "reason": "x"}\n```')
        self.assertEqual(v["score"], 0.25)
        with self.assertRaises(JudgeError):
            parse_verdict("I think it reproduces.")
        with self.assertRaises(JudgeError):
            parse_verdict('{"verdict": "maybe"}')

    def test_parse_verdict_keeps_the_first_of_several_objects(self):
        v = parse_verdict('{"verdict": "false_reproduction", "confidence": 0.8, "reason": "a"}\n'
                          '{"verdict": "reproduces", "confidence": 0.9, "reason": "b"}')
        self.assertEqual((v["verdict"], v["score"], v["reason"]), ("false_reproduction", 0.8, "a"))

    def test_openrouter_request_matches_the_agent_settings(self):
        client = ChatClient("openai/gpt-6-luna", "https://openrouter.ai/api/v1", "k")
        body = '{"choices": [{"message": {"content": "{}"}}], "usage": {}}\n200'
        with mock.patch("checker.judge.subprocess.run",
                        return_value=mock.Mock(returncode=0, stdout=body)) as run:
            client([{"role": "user", "content": "x"}], 1500)
        payload = json.loads(run.call_args.args[0][run.call_args.args[0].index("--data-binary") + 1])
        self.assertNotIn("temperature", payload)
        self.assertEqual(payload["reasoning_effort"], "none")
        self.assertEqual(payload["max_completion_tokens"], 1500)
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertEqual(payload["provider"], {"order": ["openai"], "allow_fallbacks": False})

    def test_return_value_matches_the_a3_contract(self):
        # agents/run.py requires type(accept) is bool and reason is a str.
        for mode in ("rules", "llm"):
            out = review(case(), mode=mode,
                         chat=FakeChat('{"verdict": "reproduces", "confidence": 0.6, "reason": "r"}'))
            self.assertIs(type(out["accept"]), bool)
            self.assertIsInstance(out["reason"], str)


class EvaluationTests(unittest.TestCase):
    def test_auroc(self):
        self.assertEqual(auroc([0.9, 0.8, 0.1], [True, True, False]), 1.0)
        self.assertEqual(auroc([0.5, 0.5], [True, False]), 0.5)
        self.assertIsNone(auroc([0.5], [True]))

    def test_metrics(self):
        rows = [{"false_repro": True, "flagged": True, "score": 0.9},
                {"false_repro": True, "flagged": False, "score": 0.4},
                {"false_repro": False, "flagged": True, "score": 0.6},
                {"false_repro": False, "flagged": False, "score": 0.1}]
        m = metrics(rows)
        self.assertEqual((m["tp"], m["fp"], m["fn"], m["tn"]), (1, 1, 1, 1))
        self.assertEqual((m["precision"], m["recall"], m["f1"]), (0.5, 0.5, 0.5))
        self.assertEqual(m["accepted_precision"], 0.5)
        self.assertEqual(m["auroc"], 0.75)

    def test_command_line_on_exported_rows(self):
        labels = [(True, True), (True, False), (False, False)]  # (fails, reproduces)
        codes = [GOOD_TEST, "def test_x():\n    assert False\n", GOOD_TEST]
        with tempfile.TemporaryDirectory() as tmp:
            data = Path(tmp) / "B0_run1.jsonl"
            data.write_text("".join(json.dumps(dict(
                case(instance_id=f"astropy__astropy-{i}", model_patch=patch_for(code)),
                label_fails=fails, label_reproduces=repro, label_flaky=False, label_fixed_status="pass",
            )) + "\n" for i, ((fails, repro), code) in enumerate(zip(labels, codes))))
            preds = Path(tmp) / "preds.jsonl"
            out = subprocess.run(
                [sys.executable, "-m", "checker.evaluate", str(data), "--mode", "rules",
                 "--predictions_out", str(preds)],
                capture_output=True, text=True, check=True)
            self.assertIn("| all failing | 2 | 1 | 1 | 0 | 0 | 1 | 1.00 | 1.00 | 1.00 | 1.00 | 1.00 |",
                          out.stdout)
            self.assertEqual(len(preds.read_text().splitlines()), 2)  # the passing test is skipped

            excluded = Path(tmp) / "excluded.csv"
            excluded.write_text("instance_id,reason\nastropy__astropy-1,gold_not_repro\n")
            out = subprocess.run(
                [sys.executable, "-m", "checker.evaluate", str(data), "--mode", "rules",
                 "--exclude", str(excluded), "--predictions_out", str(preds)],
                capture_output=True, text=True, check=True)
            self.assertIn("Excluded dropped: 1.", out.stdout)
            self.assertEqual(len(preds.read_text().splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
