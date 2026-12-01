import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from agents.run import Chat, RateLimitStop, Snapshot, generate, git
from scoring.trajectories import summarize
from harness.check_predictions import check


class ScriptedChat:
    model = "test-double"

    def __init__(self, *actions):
        self.actions = iter(actions)

    def __call__(self, messages, max_tokens):
        assert max_tokens >= 5
        return json.dumps(next(self.actions)), 100, 5


class AgentTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        repo = self.root / "example"
        repo.mkdir()
        git(repo, "init")
        (repo / "tests").mkdir()
        (repo / "tests/test_existing.py").write_text("def test_existing():\n    assert True\n")
        git(repo, "add", ".")
        git(repo, "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "fixture")
        self.task = {
            "repo": "example/example", "repo_url": str(repo),
            "base_commit": git(repo, "rev-parse", "HEAD").stdout.strip(),
            "instance_id": "example__example-1", "problem_statement": "See tests/test_existing.py.",
        }
        self.repo = repo
        self.snapshot = Snapshot(self.root / "cache", self.task)
        self.write = {"action": "write_test", "path": "tests/test_new.py",
                      "content": "def test_new():\n    assert 1 + 1 == 2\n"}

    def run_agent(self, condition, *actions, **tools):
        return generate(
            self.task, self.snapshot, condition, ScriptedChat(*actions),
            max_steps=len(actions), output_tokens=100, input_rate=2, output_rate=4, **tools,
        )

    def test_baseline_produces_applicable_diff_and_valid_split_rows(self):
        row, _ = self.run_agent("B0", self.write)
        self.assertAlmostEqual(row["meta"]["cost_usd"], 0.00022)
        patch = self.root / "test.diff"
        patch.write_text(row["model_patch"])
        git(self.repo, "apply", "--check", str(patch))
        out = self.root / "B0_run1.jsonl"
        tasks = Path("data/tasks/m3.jsonl").read_text().splitlines()
        out.write_text("".join(
            json.dumps(dict(row, instance_id=json.loads(task)["instance_id"])) + "\n"
            for task in tasks
        ))
        rows, errors, warnings = check(out, "m3")
        self.assertEqual((len(rows), errors, warnings), (10, [], []))

    def test_a1_searches_and_reads_only_tracked_files(self):
        row, trace = self.run_agent(
            "A1", {"action": "search", "query": "test_existing"},
            {"action": "view_file", "path": "tests/test_existing.py"}, self.write,
            {"action": "submit"},
        )
        self.assertIn("tests/test_existing.py:1:", trace[0]["output"])
        self.assertIn("1: def test_existing", trace[1]["output"])
        self.assertTrue(row["model_patch"])
        self.assertEqual(row["meta"]["steps"], 4)
        self.assertNotIn("1: def test_existing", self.snapshot.view("../tests/test_existing.py"))

    def test_a1_can_recover_from_an_empty_submit(self):
        submit = {"action": "submit"}
        row, trace = self.run_agent("A1", submit, self.write, submit)
        self.assertEqual(trace[0]["status"], "invalid")
        self.assertTrue(row["model_patch"])

    def test_bounded_a1_submits_first_valid_candidate_after_lookup(self):
        search = {"action": "search", "query": "test_existing"}
        row, trace = self.run_agent("A1", search, search, self.write, exploration_limit=1)
        self.assertTrue(row["model_patch"])
        self.assertEqual(trace[1]["status"], "invalid")
        self.assertEqual(trace[-1]["action"], "submit")
        self.assertEqual(trace[-1]["input"], row["model_patch"])

    def test_stopping_blocks_duplicate_test_execution(self):
        calls = []
        def execute(instance_id, patch):
            calls.append(patch)
            return {"status": "pass", "failure_kind": None, "log": "passed"}
        row, trace = self.run_agent(
            "A2stop", self.write, {"action": "run_test"}, {"action": "run_test"},
            {"action": "submit"}, run_test=execute,
        )
        self.assertEqual(len(calls), 1)
        self.assertEqual(trace[2]["status"], "invalid")
        self.assertIn("Duplicate action blocked", trace[2]["output"])
        self.assertTrue(row["model_patch"])

    def test_stopping_reserves_submission_for_an_executed_failure(self):
        def execute(instance_id, patch):
            return {"status": "fail", "failure_kind": "assertion", "log": "failed"}
        actions = [self.write, {"action": "run_test"}, {"action": "search", "query": "unused"},
                   {"action": "submit"}]
        row, trace = self.run_agent("A2stop", *actions, run_test=execute)
        self.assertEqual(row["meta"]["steps"], 2)
        self.assertTrue(row["model_patch"])
        self.assertEqual(trace[-1]["source"], "stopping_controller")

    def test_stopping_restores_a_tested_failure_after_token_exhaustion(self):
        def execute(instance_id, patch):
            return {"status": "fail", "failure_kind": "assertion", "log": "failed"}
        actions = iter([self.write, {"action": "run_test"},
                        dict(self.write, content="def test_new():\n    assert 3 == 3\n")])
        def chat(messages, remaining):
            action = next(actions)
            return json.dumps(action), 100, 5
        chat.model = "test-double"
        row, trace = generate(
            self.task, self.snapshot, "A2stop", chat, max_steps=12, output_tokens=15,
            input_rate=0, output_rate=0, run_test=execute,
        )
        self.assertIn("assert 1 + 1 == 2", row["model_patch"])
        self.assertEqual(trace[-1]["source"], "stopping_controller")
        self.assertEqual(row["meta"]["steps"], 3)

    def test_stopping_does_not_auto_submit_import_errors(self):
        def execute(instance_id, patch):
            return {"status": "error", "failure_kind": "import", "log": "missing"}
        row, trace = self.run_agent(
            "A2stop", self.write, {"action": "run_test"}, {"action": "submit", "discard": True},
            run_test=execute,
        )
        self.assertEqual(row["model_patch"], "")
        self.assertFalse(any(step.get("source") == "stopping_controller" for step in trace))

    def test_a2_can_revise_after_import_error(self):
        statuses = iter(("error", "fail"))

        def run_test(instance_id, patch):
            status = next(statuses)
            return {"status": status, "failure_kind": "import" if status == "error" else "assertion",
                    "log": "buggy test output"}

        run = {"action": "run_test"}
        revised = dict(self.write, content=self.write["content"].replace("1 + 1", "2"))
        row, trace = self.run_agent(
            "A2", self.write, run, revised, run, {"action": "submit"}, run_test=run_test,
        )
        self.assertEqual([step["status"] for step in trace if step["action"] == "run_test"], ["error", "fail"])
        self.assertIn("assert 2 == 2", row["model_patch"])

    def test_a3_requires_review_of_the_exact_candidate(self):
        def run_test(instance_id, patch):
            return {"status": "fail", "failure_kind": "assertion", "log": "buggy test output"}

        def checker(data):
            self.assertEqual(data["buggy_log"], "buggy test output")
            self.assertFalse(any("fixed" in key or "label" in key for key in data))
            return {"accept": True, "reason": "Issue and failure align."}

        run = {"action": "run_test"}
        review = {"action": "checker"}
        submit = {"action": "submit"}
        row, _ = self.run_agent("A3", self.write, run, review, submit, run_test=run_test, checker=checker)
        self.assertTrue(row["model_patch"])
        row, _ = self.run_agent(
            "A3", self.write, run, review, self.write, run, submit, run_test=run_test, checker=checker,
        )
        self.assertEqual(row["model_patch"], "")

    def test_a3_keeps_approval_when_the_same_test_is_rerun(self):
        def runner(*statuses):
            results = iter(statuses)
            return lambda instance_id, patch: {
                "status": next(results), "failure_kind": "assertion", "log": "buggy output"}

        def checker(data):
            return {"accept": True, "reason": "ok"}

        run, review, submit = {"action": "run_test"}, {"action": "checker"}, {"action": "submit"}
        row, _ = self.run_agent("A3", self.write, run, review, run, submit,
                                run_test=runner("fail", "fail"), checker=checker)
        self.assertTrue(row["model_patch"])
        # A rerun that no longer fails loses the approval.
        row, _ = self.run_agent("A3", self.write, run, review, run, submit,
                                run_test=runner("fail", "pass"), checker=checker)
        self.assertEqual(row["model_patch"], "")

    def test_a3_can_submit_as_soon_as_the_checker_approves(self):
        def run_test(instance_id, patch):
            return {"status": "fail", "failure_kind": "assertion", "log": "buggy output"}

        def checker(data):
            return {"accept": True, "reason": "ok"}

        # Without the option the model rewrites the approved test and loses it.
        actions = (self.write, {"action": "run_test"}, {"action": "checker"}, self.write)
        row, _ = self.run_agent("A3", *actions, run_test=run_test, checker=checker)
        self.assertEqual(row["model_patch"], "")
        row, trace = generate(
            self.task, self.snapshot, "A3", ScriptedChat(*actions), max_steps=len(actions),
            output_tokens=100, input_rate=2, output_rate=4, run_test=run_test, checker=checker,
            submit_on_accept=True,
        )
        self.assertTrue(row["model_patch"])
        self.assertEqual(trace[-1]["action"], "submit")

    def test_a3_records_checker_usage_separately(self):
        def run_test(instance_id, patch):
            return {"status": "fail", "failure_kind": "assertion", "log": "buggy test output"}

        def checker(data):
            return {"accept": True, "reason": "ok", "prompt_tokens": 1000, "completion_tokens": 100}

        row, _ = self.run_agent("A3", self.write, {"action": "run_test"}, {"action": "checker"},
                                {"action": "submit"}, run_test=run_test, checker=checker)
        self.assertEqual((row["meta"]["checker_prompt_tokens"],
                          row["meta"]["checker_completion_tokens"]), (1000, 100))
        self.assertIn("checker_cost_usd", row["meta"])

    def test_a3_records_checker_usage_across_rejected_and_accepted_reviews(self):
        from checker.integration import review

        def execute(instance_id, patch):
            return {"status": "fail", "failure_kind": "assertion", "log": "AssertionError"}

        verdicts = iter(("false_reproduction", "reproduces"))
        def judge(messages, max_tokens):
            return json.dumps({"verdict": next(verdicts), "confidence": 0.99, "reason": "reviewed"}), 900, 60

        def checker(case):
            return review(case, mode="llm", chat=judge)

        actions = [self.write, {"action": "run_test"}, {"action": "checker"},
                   {"action": "checker"}, {"action": "submit"}]
        row, trace = self.run_agent("A3", *actions, run_test=execute, checker=checker,
                                    checker_input_rate=3, checker_output_rate=9)
        meta = row["meta"]
        self.assertTrue(row["model_patch"])
        self.assertEqual(meta["checker_calls"], 2)
        self.assertEqual(meta["checker_prompt_tokens"], 1800)
        self.assertEqual(meta["checker_completion_tokens"], 120)
        self.assertEqual(meta["prompt_tokens"], meta["generation_prompt_tokens"] + 1800)
        self.assertEqual(meta["completion_tokens"], meta["generation_completion_tokens"] + 120)
        self.assertAlmostEqual(meta["checker_cost_usd"], (1800 * 3 + 120 * 9) / 1e6)
        self.assertAlmostEqual(meta["cost_usd"], meta["generation_cost_usd"] + meta["checker_cost_usd"])
        checks = [step["output"] for step in trace if step["action"] == "checker"]
        self.assertEqual([out["accept"] for out in checks], [False, True])
        self.assertEqual(checks[0]["source"], "llm")
        self.assertIn("score", checks[0])
        self.assertEqual(checks[0]["prompt_tokens"], 900)

    def test_actual_rule_checker_remains_zero_cost(self):
        from checker.integration import review

        def execute(instance_id, patch):
            return {"status": "fail", "failure_kind": "assertion", "log": "AssertionError"}

        row, trace = self.run_agent(
            "A3", self.write, {"action": "run_test"}, {"action": "checker"}, {"action": "submit", "discard": True},
            run_test=execute, checker=lambda case: review(case, mode="rules"),
        )
        self.assertEqual(row["model_patch"], "")
        self.assertEqual(row["meta"]["checker_cost_usd"], 0)
        self.assertEqual(row["meta"]["checker_calls"], 1)
        self.assertEqual(trace[-2]["output"]["source"], "rules")

    def test_groq_uses_json_mode_without_putting_the_key_in_arguments(self):
        chat = Chat("openai/gpt-oss-120b", "https://api.groq.com/openai/v1", "example-key")
        reply = {
            "choices": [{"message": {"content": '{"action":"submit"}'}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }
        with patch("agents.run.subprocess.run") as curl:
            curl.return_value.returncode = 0
            curl.return_value.stdout = json.dumps(reply) + "\n200"
            content, prompt, completion = chat([{"role": "user", "content": "test"}], 100)
        self.assertEqual((json.loads(content), prompt, completion), ({"action": "submit"}, 10, 5))
        command = curl.call_args.args[0]
        payload = json.loads(command[command.index("--data-binary") + 1])
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertEqual(payload["max_completion_tokens"], 100)
        self.assertNotIn("example-key", " ".join(command))
        self.assertIn("example-key", curl.call_args.kwargs["input"])

    def test_openai_uses_supported_json_request_settings(self):
        chat = Chat("gpt-6-luna", "https://api.openai.com/v1", "example-key")
        response = {"choices": [{"message": {"content": '{"action":"submit"}'}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        with patch.object(chat, "groq_request", return_value=response) as request:
            content, prompt, completion = chat([{"role": "user", "content": "JSON action"}], 100)
        payload = request.call_args.args[0]
        self.assertEqual(payload["max_completion_tokens"], 100)
        self.assertEqual(payload["reasoning_effort"], "none")
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertNotIn("max_tokens", payload)
        self.assertNotIn("temperature", payload)
        self.assertEqual((json.loads(content), prompt, completion), ({"action": "submit"}, 10, 5))

    def test_openrouter_pins_openai_with_the_same_request_settings(self):
        chat = Chat("openai/gpt-6-luna", "https://openrouter.ai/api/v1", "example-key")
        response = {"choices": [{"message": {"content": '{"action":"submit"}'}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        with patch.object(chat, "groq_request", return_value=response) as request:
            content, prompt, completion = chat([{"role": "user", "content": "JSON action"}], 100)
        payload = request.call_args.args[0]
        self.assertEqual(payload["provider"], {"order": ["openai"], "allow_fallbacks": False})
        self.assertEqual(payload["max_completion_tokens"], 100)
        self.assertEqual(payload["reasoning_effort"], "none")
        self.assertEqual(payload["response_format"], {"type": "json_object"})
        self.assertNotIn("max_tokens", payload)
        self.assertNotIn("temperature", payload)
        self.assertEqual((json.loads(content), prompt, completion), ({"action": "submit"}, 10, 5))

    def test_openrouter_keeps_the_first_json_action(self):
        chat = Chat("openai/gpt-6-luna", "https://openrouter.ai/api/v1", "example-key")
        raw = '{"action":"search","query":"def hstack"}\n\n{"action":"search","query":"hstack("}'
        response = {"choices": [{"message": {"content": raw}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 5}}
        with patch.object(chat, "groq_request", return_value=response):
            content, _, _ = chat([{"role": "user", "content": "JSON action"}], 100)
        self.assertEqual(json.loads(content), {"action": "search", "query": "def hstack"})
        response["choices"][0]["message"]["content"] = 'Need the helper first.\n\n{"action":"search","query":"vstack"}'
        with patch.object(chat, "groq_request", return_value=response):
            content, _, _ = chat([{"role": "user", "content": "JSON action"}], 100)
        self.assertEqual(json.loads(content), {"action": "search", "query": "vstack"})
        for raw in ('{"action":"submit"}', "not json", ""):
            response["choices"][0]["message"]["content"] = raw
            with patch.object(chat, "groq_request", return_value=response):
                self.assertEqual(chat([{"role": "user", "content": "x"}], 100)[0], raw)

    def test_groq_agent_translates_the_registered_tool_arguments(self):
        chat = Chat("openai/gpt-oss-120b", "https://api.groq.com/openai/v1",
                    "example-key", structured_actions=True)
        response = {
            "choices": [{"message": {"tool_calls": [{
                "function": {"name": "regression_action",
                             "arguments": '{"action":"search","query":"test_existing"}'},
            }]}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }
        with patch.object(chat, "groq_request", return_value=response) as request:
            content, _, _ = chat([{"role": "system", "content": "Choose an action."}], 100)
        self.assertEqual(json.loads(content), {"action": "search", "query": "test_existing"})
        payload = request.call_args.args[0]
        self.assertEqual(payload["tool_choice"], "auto")
        names = [tool["function"]["name"] for tool in payload["tools"]]
        self.assertEqual(names[0], "regression_action")
        self.assertIn("run_test", names)
        self.assertNotIn("response_format", payload)

    def test_groq_agent_maps_an_action_named_tool_call_to_that_action(self):
        chat = Chat("openai/gpt-oss-120b", "https://api.groq.com/openai/v1",
                    "example-key", structured_actions=True)
        response = {
            "choices": [{"message": {"tool_calls": [{
                "function": {"name": "run_test", "arguments": "{}"},
            }]}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }
        with patch.object(chat, "groq_request", return_value=response):
            content, prompt, completion = chat([{"role": "system", "content": "Choose."}], 100)
        self.assertEqual((json.loads(content), prompt, completion), ({"action": "run_test"}, 10, 5))

    def test_groq_rate_limit_waits_without_using_up_attempts(self):
        chat = Chat("openai/gpt-oss-120b", "https://api.groq.com/openai/v1", "example-key")
        limited = json.dumps({"error": {"message": "Please try again in 1m2.5s."}}) + "\n429"
        ok = json.dumps({
            "choices": [{"message": {"content": '{"action":"submit"}'}}],
            "usage": {"prompt_tokens": 10, "completion_tokens": 5},
        }) + "\n200"
        with patch("agents.run.subprocess.run") as curl, patch("agents.run.time.sleep") as sleep:
            curl.return_value.returncode = 0
            outputs = iter([limited] * 4 + [ok])
            type(curl.return_value).stdout = property(lambda _: next(outputs))
            content, _, _ = chat([{"role": "user", "content": "test"}], 100)
        self.assertEqual(json.loads(content), {"action": "submit"})
        self.assertEqual(curl.call_count, 5)
        self.assertAlmostEqual(sleep.call_args.args[0], 61)
        self.assertAlmostEqual(chat.rate_limit_wait_s, 4 * 61)

    def test_groq_long_rate_limit_stops_the_run(self):
        chat = Chat("openai/gpt-oss-120b", "https://api.groq.com/openai/v1", "example-key")
        limited = json.dumps({"error": {"message": "Please try again in 2h5m."}}) + "\n429"
        with patch("agents.run.subprocess.run") as curl:
            curl.return_value.returncode = 0
            curl.return_value.stdout = limited
            with self.assertRaises(RateLimitStop):
                chat([{"role": "user", "content": "test"}], 100)

    def test_exhausted_model_retries_record_empty_prediction(self):
        chat = Chat("local", "http://127.0.0.1:11434/v1", "ollama")
        with patch("agents.run.urlopen", side_effect=URLError("offline")) as request:
            with patch("agents.run.time.sleep"):
                row, trace = generate(self.task, self.snapshot, "B0", chat, max_steps=1,
                                      output_tokens=100, input_rate=0, output_rate=0)
        self.assertEqual(request.call_count, 3)
        self.assertEqual(row["model_patch"], "")
        self.assertIn("generation_error", row["meta"])
        self.assertEqual(trace[-1]["action"], "model_error")

    def test_trajectory_summary_tracks_revisions_and_exact_submissions(self):
        path = self.root / "trace.json"
        path.write_text(json.dumps([
            {"action": "run_test", "status": "error", "input": "old",
             "output": {"failure_kind": "import"}},
            {"action": "run_test", "status": "fail", "input": "new"},
            {"action": "run_test", "status": "fail", "input": "new"},
        ]))
        row = {"model_patch": "new", "meta": {"trajectory_path": path.name}}
        counts = summarize([row], self.root)
        self.assertEqual(counts["repair_opportunities"], 1)
        self.assertEqual(counts["repaired_issues"], 1)
        self.assertEqual(counts["tested_submission"], 1)
        self.assertEqual(counts["submitted_with_import_or_setup_error"], 0)
        self.assertEqual(counts["loops"], 1)
        row["model_patch"] = "old"
        self.assertEqual(summarize([row], self.root)["submitted_with_import_or_setup_error"], 1)

    def test_patch_rejects_paths_outside_new_test_files(self):
        for path in ("../tests/test_new.py", "tests/test_existing.py", "src/test_new.py", "tests/setup.py"):
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.snapshot.patch(path, self.write["content"])

    def test_different_file_windows_are_not_counted_as_loops(self):
        path = self.root / "trace.json"
        path.write_text(json.dumps([
            {"action": "view_file", "input": "source.py", "output": "1: first"},
            {"action": "view_file", "input": "source.py", "output": "101: later"},
            {"action": "view_file", "input": "source.py", "output": "101: later"},
        ]))
        row = {"model_patch": "", "meta": {"trajectory_path": path.name}}
        self.assertEqual(summarize([row], self.root)["loops"], 1)

