"""Shared paths and helpers for the harness and scoring scripts.

All scripts must run with the SWT-bench virtualenv python, for example:
    ~/swt-bench/.venv/bin/python -m harness.make_splits
"""
import json
import os
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = REPO_ROOT / "data"
SPLITS_DIR = DATA_DIR / "splits"
RESULTS_DIR = REPO_ROOT / "results"

DATASET_NAME = "princeton-nlp/SWE-bench_Lite"


def load_env():
    """Read KEY=VALUE lines from .env into os.environ (without overriding)."""
    env_file = REPO_ROOT / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip())


load_env()
SWT_BENCH_DIR = Path(os.path.expanduser(os.environ.get("SWT_BENCH_DIR", "~/swt-bench")))
SWT_PYTHON = SWT_BENCH_DIR / ".venv" / "bin" / "python"
SWT_LOG_DIR = SWT_BENCH_DIR / "run_instance_swt_logs"

# Make the SWT-bench package ("src.*") importable.
if str(SWT_BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(SWT_BENCH_DIR))


def load_instances():
    """Return SWT-bench Lite instances as a dict: instance_id -> instance.

    Each instance has the SWE-bench fields plus golden_test_patch and golden_code_patch.
    The golden patches are ground truth for scoring only. Never give them to an agent.
    """
    from src.dataset import load_swebench_dataset

    # SWT-bench reads its filter file with a relative path, so run from its folder.
    old_cwd = os.getcwd()
    os.chdir(SWT_BENCH_DIR)
    try:
        instances = load_swebench_dataset(DATASET_NAME, "test", is_swt=False, filter_swt=True)
    finally:
        os.chdir(old_cwd)
    return {inst["instance_id"]: inst for inst in instances}


def read_split(name):
    """Read data/splits/<name>.txt and return a list of instance ids."""
    path = SPLITS_DIR / f"{name}.txt"
    return [line.strip() for line in path.read_text().splitlines() if line.strip()]


def read_jsonl(path):
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        for row in rows:
            f.write(json.dumps(row) + "\n")
