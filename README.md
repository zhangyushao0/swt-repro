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

**Start here: [docs/harness_guide.md](docs/harness_guide.md)** explains what to hand over to
the evaluation harness (file format, where tests must go, self-check) and what comes back.

## Layout

```
schemas/        interface formats between components
data/splits/    m3.txt (10, Milestone 3), dev.txt (30), test.txt (70)
data/tasks/     task inputs agents may use (no answers), one file per split
harness/        Docker evaluation + buggy-only execution tool      (Zunyu)
scoring/        funnel metrics, reruns, bootstrap CI, McNemar      (Zunyu)
agents/         B0, A1-A3                                          (Krinal)
checker/        rule-based checker + LLM judge, see schemas/checker.md (Jayant)
results/        predictions, eval summaries, tables, checker data (raw logs are git-ignored)
docs/           experiment log, notes for milestones and report
```

## Workflow

- `main` only changes through pull requests. Work on your own branch.
- Commit messages follow [Conventional Commits](https://www.conventionalcommits.org/):
  `feat(harness): ...`, `fix(scoring): ...`, `docs: ...`, `test: ...`, `chore: ...`.
  Scopes: `harness`, `scoring`, `agents`, `checker`, `data`, `schemas`.
- Put API keys in `.env` (copy `.env.example`). Never commit `.env`.
- After every experiment, add an entry to `docs/experiment_log.md`.

## Quick reference

See the [agent runner guide](agents/README.md) to generate Milestone 3 predictions.
Checking predictions needs only Python 3:

```bash
python harness/check_predictions.py results/predictions/B0_run1.jsonl --split m3
```

Evaluation needs Linux or WSL2 with Docker; setup is in section 2 of the guide.
With the harness installed:

```bash
PY=~/swt-bench/.venv/bin/python
$PY -m harness.run_eval --predictions results/predictions/B0_run1.jsonl --condition B0 --run 1 --split m3
$PY -m scoring.score B0_run1 --split m3 --out results/tables/B0_run1_m3.md
$PY -m harness.export_checker_data B0_run1
```

The splits in `data/splits/` are fixed (seed 42). Do not regenerate them.

## Deadlines

- Nov 19: Milestone 3 (results, failures, iteration; 2-3 pages)
- Dec 3: final PDF report + code + 8-10 min recorded demo
