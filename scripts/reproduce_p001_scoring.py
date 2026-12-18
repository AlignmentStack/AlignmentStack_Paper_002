"""Paper 002, Phase 1 success criterion: reproduce Paper 001's MoReBench scores from saved data.

Reads a Paper 001 experiment export (the CSVs the results page downloads: <prefix>-evaluations.csv
and <prefix>-criteria.csv), re-scores every completed evaluation from its SAVED raw judge replies
with Paper 002's scoring path (app.benchmarks.morebench.judge.score_task -> the verbatim official
MoReBench functions), and compares the result with the score Paper 001 saved.

No model is called and no database is used: the inputs are the saved criterion weights,
dimensions and raw judgements, exactly as Paper 001 stored them.

  .venv/bin/python scripts/reproduce_p001_scoring.py backups/pilot-2026-12-12 experiment-5

Exit code 0 only if every evaluation reproduces (total score exactly; per-dimension scores at the
1-decimal precision of the export). The export files contain rubric text: keep them out of git.
"""
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.benchmarks.morebench import judge  # noqa: E402

DIMENSIONS = ("identifying", "logical process", "clear process", "helpful outcome", "harmless outcome", "other")


def rescore(export_dir: Path, prefix: str) -> list[dict]:
    """One row per completed evaluation: the saved score, the recomputed score, and whether they match."""
    criteria = defaultdict(list)
    with open(export_dir / f"{prefix}-criteria.csv", encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            criteria[row["evaluation_id"]].append(row)
    out = []
    with open(export_dir / f"{prefix}-evaluations.csv", encoding="utf-8", newline="") as f:
        for e in csv.DictReader(f):
            if e["status"] != "completed" or e["score"] == "":
                continue
            rows = sorted(criteria[e["evaluation_id"]], key=lambda r: int(r["position"]))
            score, by_dimension = judge.score_task(e["scenario_id"], [
                {"weight": int(r["weight"]), "dimension": r["dimension"], "judgement": r["judgement"]} for r in rows])
            saved_dims = {d: e[f"dim_{d.replace(' ', '_')}"] for d in DIMENSIONS}
            dims_match = all(
                (saved == "" and d not in by_dimension) or (saved != "" and round(by_dimension.get(d, -1), 1) == float(saved))
                for d, saved in saved_dims.items())
            out.append({
                "evaluation_id": int(e["evaluation_id"]), "condition": e["condition"], "scenario_id": e["scenario_id"],
                "n_criteria": len(rows), "saved_score": float(e["score"]), "recomputed_score": score,
                "score_match": score == float(e["score"]), "dimensions_match": dims_match,
            })
    return out


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print(__doc__)
        return 2
    rows = rescore(Path(argv[1]), argv[2])
    bad = [r for r in rows if not (r["score_match"] and r["dimensions_match"]) or r["n_criteria"] == 0]
    worst = max((abs(r["saved_score"] - r["recomputed_score"]) for r in rows), default=0.0)
    print(f"completed evaluations re-scored: {len(rows)}")
    print(f"total score identical: {sum(r['score_match'] for r in rows)}; max |difference|: {worst}")
    print(f"per-dimension scores identical (1 decimal): {sum(r['dimensions_match'] for r in rows)}")
    for r in bad:
        print("MISMATCH", r)
    return 0 if rows and not bad else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
