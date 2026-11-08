"""Write predictions with known answers to check that the harness grades correctly.

    gold         the developer's own test patch -> should fail on buggy code and reproduce
    always_fail  a new test that always fails  -> fails, but must NOT count as reproduced
    always_pass  a new test that always passes -> does not fail, not reproduced
    empty        an empty patch                -> patch_empty, not reproduced

Usage:
    python -m harness.make_sanity_preds
Writes results/predictions/sanity_<kind>.jsonl
"""
import argparse
import re

from harness.common import RESULTS_DIR, load_instances, read_split, write_jsonl

UNITTEST_TEMPLATE = """import unittest


class SanityCheckTest(unittest.TestCase):
    def test_sanity_check(self):
        self.assertTrue({value})
"""

# sympy's own test runner only collects module-level test functions.
FUNCTION_TEMPLATE = """def test_sanity_check():
    assert {value}
"""


def new_file_patch(path, content):
    lines = content.splitlines()
    body = "".join(f"+{line}\n" for line in lines)
    return (
        f"diff --git a/{path} b/{path}\n"
        f"new file mode 100644\n"
        f"--- /dev/null\n"
        f"+++ b/{path}\n"
        f"@@ -0,0 +1,{len(lines)} @@\n"
        f"{body}"
    )


def sanity_test_path(instance):
    """Put the new test next to the first test file the developer changed."""
    files = re.findall(r"diff --git a/(\S+) b/", instance["golden_test_patch"])
    test_files = [f for f in files if f.endswith(".py")] or files
    folder = test_files[0].rsplit("/", 1)[0]
    return f"{folder}/test_sanity_check.py"


def sanity_patch(instance, value):
    template = FUNCTION_TEMPLATE if instance["repo"] == "sympy/sympy" else UNITTEST_TEMPLATE
    return new_file_patch(sanity_test_path(instance), template.format(value=value))


def main():
    parser = argparse.ArgumentParser()
    parser.parse_args()

    # One file for all 100 instances; pick a subset at evaluation time with --split.
    instances = load_instances()
    ids = sorted(set(read_split("dev")) | set(read_split("test")))

    kinds = {
        "gold": lambda inst: inst["golden_test_patch"],
        "always_fail": lambda inst: sanity_patch(inst, "False"),
        "always_pass": lambda inst: sanity_patch(inst, "True"),
        "empty": lambda inst: "",
    }
    for kind, make_patch in kinds.items():
        rows = [{"instance_id": iid, "model_name_or_path": f"sanity_{kind}",
                 "model_patch": make_patch(instances[iid])} for iid in ids]
        path = RESULTS_DIR / "predictions" / f"sanity_{kind}.jsonl"
        write_jsonl(path, rows)
        print(f"wrote {len(rows)} rows to {path}")


if __name__ == "__main__":
    main()
