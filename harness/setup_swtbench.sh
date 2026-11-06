#!/usr/bin/env bash
# Set up the official SWT-bench harness that our scripts call.
# Run this inside Linux or WSL2 with Docker available.
#
# Usage: bash harness/setup_swtbench.sh
#
# SWT_BENCH_DIR can be set in .env. Default: ~/swt-bench
set -euo pipefail

# Pinned so every teammate evaluates with exactly the same harness code.
SWT_BENCH_COMMIT="be12d4c"
SWT_BENCH_REPO="https://github.com/logic-star-ai/swt-bench.git"

REPO_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ -f "$REPO_ROOT/.env" ]; then
    set -a
    source "$REPO_ROOT/.env"
    set +a
fi
SWT_BENCH_DIR="${SWT_BENCH_DIR:-$HOME/swt-bench}"
SWT_BENCH_DIR="${SWT_BENCH_DIR/#\~/$HOME}"

if ! command -v docker > /dev/null; then
    echo "docker not found. Start Docker (on Windows: Docker Desktop with WSL integration)."
    exit 1
fi
docker info > /dev/null

if [ ! -d "$SWT_BENCH_DIR/.git" ]; then
    git clone "$SWT_BENCH_REPO" "$SWT_BENCH_DIR"
fi
cd "$SWT_BENCH_DIR"
git fetch --quiet origin || true
git checkout --quiet "$SWT_BENCH_COMMIT"

# Python environment for the harness (our scripts use the same one).
if command -v uv > /dev/null; then
    uv venv -q -p 3.12 .venv
    uv pip install -q -p .venv/bin/python -e .
else
    python3 -m venv .venv
    .venv/bin/pip install -q -e .
fi

echo "SWT-bench ready at $SWT_BENCH_DIR (commit $SWT_BENCH_COMMIT)"
echo "Python: $SWT_BENCH_DIR/.venv/bin/python"
