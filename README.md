# Evaluating LLM-Generated Bug Reproduction Tests

NYU Generative AI Engineering, final project.
Team: Zunyu Zhang, Krinal Kathiriya, Jayant Katiyar.

Given a GitHub issue and the repository at the buggy commit, an LLM writes a test that should
fail because of the reported bug. We measure how often failing tests fail for the wrong reason
(import/setup errors, wrong assertion, different bug), compare a one-shot baseline with agents,
and test whether a checker without the developer fix can detect false reproductions.

Data: 100 issues from SWT-bench Lite (30 dev / 70 test). The developer fix is used only for
scoring. Agents and checkers never see it.

## Conditions

| ID | What it adds | Hypothesis |
|----|--------------|------------|
| B0 | One-shot: issue + files it names, no execution | baseline |
| A1 | + repository search and file viewing | fewer "different bug" failures |
| A2 | + run the test and revise | fewer import/setup failures |
| A3 | + fix-free checker as verifier | fewer false reproductions |

## Layout

```
schemas/        interface formats between components (agree on these first)
data/splits/    dev.txt, test.txt, excluded.csv
harness/        Docker evaluation + buggy-only execution tool      (Zunyu)
scoring/        funnel metrics, reruns, bootstrap CI, McNemar      (Zunyu)
agents/         B0, A1-A3                                          (Krinal)
checker/        rule-based checker and LLM judge                   (Jayant)
results/        summary tables (raw logs are git-ignored)
docs/           experiment log, notes for milestones and report
```

## Workflow

- `main` only changes through pull requests. Work on your own branch.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/):
  `feat(harness): ...`, `fix(scoring): ...`, `docs: ...`, `test: ...`, `chore: ...`.
  Scopes: `harness`, `scoring`, `agents`, `checker`, `data`, `schemas`.
- Put API keys in `.env` (copy `.env.example`). Never commit `.env`.
- After every experiment, add an entry to `docs/experiment_log.md`.

## Setup

Requires Linux or WSL2 with Docker, about 120 GB free disk, 16 GB RAM.
The first build of each repository's Docker image takes a while; later runs reuse it.

```bash
cp .env.example .env                 # then fill in the values
bash harness/setup_swtbench.sh       # clones the pinned SWT-bench harness to ~/swt-bench
PY=~/swt-bench/.venv/bin/python      # all our scripts run with this python, from the repo root
```

## Running

```bash
# 1. Evaluate predictions (3 reruns each). Writes results/eval/<condition>_run<run>/
$PY -m harness.run_eval --predictions results/predictions/B0_run1.jsonl --condition B0 --run 1 --split dev

# 2. Tables: funnel with 95% CIs, failure kinds, cost, paired McNemar tests
$PY -m scoring.score B0_run1 A2_run1 --split dev

# Run a test on the buggy code only (what A2/A3 agents use)
$PY -m harness.exec_tool django__django-11099 my_test.diff
```

Sanity check of the harness (known answers: the developer test must reproduce, an
always-failing test must not):

```bash
$PY -m harness.make_sanity_preds --split dev
for k in gold always_fail always_pass empty; do
  $PY -m harness.run_eval --predictions results/predictions/sanity_$k.jsonl --condition sanity_$k --split dev
done
$PY -m scoring.score sanity_gold_run1 sanity_always_fail_run1 sanity_always_pass_run1 sanity_empty_run1
```

The dev/test split is fixed in `data/splits/` (made by `harness/make_splits.py`, seed 42).
Do not regenerate it.

## Deadlines

- Nov 19: Milestone 3 (results, failures, iteration; 2-3 pages)
- Dec 3: final PDF report + code + 8-10 min recorded demo
