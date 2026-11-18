"""Checker entry point used by the A3 agent and by checker/evaluate.py.

    from checker.integration import review
    out = review(case)   # case: the input fields in schemas/checker.md
    out["accept"], out["reason"], out["score"]

A3 runs it as:  python -m agents.run A3 ... --checker checker.integration:review

Modes (CHECKER_MODE in .env, or the `mode` argument):
    rules   rule-based checker only (free, deterministic)
    llm     rules first; cases the rules cannot settle go to the LLM judge
            (default when an LLM is configured, otherwise rules)
"""
import os

from checker import rules
from checker.judge import JudgeError, chat_from_env, judge
from harness.common import load_env

load_env()  # CHECKER_MODE / CHECKER_THRESHOLD may be set in .env

# The only fields the checker may read. Everything else (labels, fixed-code results) is dropped.
INPUT_FIELDS = ("instance_id", "condition", "run", "repo", "problem_statement", "model_patch",
                "buggy_status", "buggy_failure_kind", "buggy_log")
LLM_WEIGHT = 0.7  # final score = 0.7 * judge + 0.3 * rules

_chat = None


def _default_chat():
    global _chat
    if _chat is None:
        _chat = chat_from_env() or False
    return _chat or None


def review(case, *, mode=None, chat=None, threshold=None):
    """Return {"accept", "reason", "score", "source", "findings", "prompt_tokens", "completion_tokens"}.

    accept is True when the test looks like a true reproduction. score is the estimated
    probability of a false reproduction; accept = score < threshold (default 0.5).
    """
    case = {k: case.get(k) for k in INPUT_FIELDS}
    threshold = float(threshold if threshold is not None else os.environ.get("CHECKER_THRESHOLD", 0.5))
    mode = mode or os.environ.get("CHECKER_MODE")
    if mode not in (None, "rules", "llm"):
        raise ValueError(f"unknown checker mode {mode!r}")
    if mode != "rules" and chat is None:
        chat = _default_chat()
    if mode == "llm" and chat is None:
        raise RuntimeError("llm mode needs an LLM: fill in LLM_API_KEY, LLM_BASE_URL and LLM_MODEL "
                           "(or CHECKER_LLM_*) in .env")

    assessment = rules.assess(case)
    score, source = assessment["score"], "rules"
    reason = "; ".join(assessment["findings"])
    usage = {"prompt_tokens": 0, "completion_tokens": 0}

    if chat is not None and mode != "rules" and not assessment["hard"]:
        try:
            verdict = judge(case, chat, assessment["findings"])
            score = round(LLM_WEIGHT * verdict["score"] + (1 - LLM_WEIGHT) * assessment["score"], 3)
            source = "llm"
            reason = f"{verdict['reason']} (rules: {reason})"
            usage = {"prompt_tokens": verdict["prompt_tokens"],
                     "completion_tokens": verdict["completion_tokens"]}
        except JudgeError as e:
            source = "rules_fallback"
            reason = f"{reason} (LLM judge unavailable: {e})"

    accept = score < threshold
    return {"accept": accept, "reason": reason, "score": score, "source": source,
            "findings": assessment["findings"], **usage}
