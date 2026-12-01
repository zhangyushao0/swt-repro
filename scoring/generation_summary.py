"""Report generation and trajectory metrics; does not infer reproduction labels."""
import argparse
import json
from pathlib import Path
from scoring.trajectories import summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("predictions", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    reports = []
    for path in args.predictions:
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
        ids = [row["instance_id"] for row in rows]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate instance IDs: {path}")
        configurations = {json.dumps(row["meta"].get("settings", {}), sort_keys=True) for row in rows}
        if len(configurations) > 1:
            raise ValueError(f"Mixed configurations: {path}")
        settings = json.loads(next(iter(configurations))) if configurations else {}
        metrics = summarize(rows)
        metrics.update(run=path.stem, split=settings.get("split", "m3"),
                       model=settings.get("llm"), scored=False,
                       prompt_tokens=sum(r["meta"].get("prompt_tokens", 0) for r in rows),
                       completion_tokens=sum(r["meta"].get("completion_tokens", 0) for r in rows),
                       estimated_usd=sum(r["meta"].get("cost_usd", 0) for r in rows),
                       issue_wall_time_s=sum(r["meta"].get("wall_time_s", 0) for r in rows),
                       model_calls=sum(r["meta"].get("steps", 0) for r in rows),
                       generation_errors=sum(bool(r["meta"].get("generation_error")) for r in rows))
        metrics["no_submission"] = len(rows) - metrics["submissions"]
        reports.append(metrics)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(reports, indent=2) + "\n")
    print(args.out)


if __name__ == "__main__":
    main()
