"""Paper 002, Phase 1: provenance, database separation from Paper 001, and reproduction of Paper 001
scores from saved judgements. No database, no API."""
import csv
import hashlib
import importlib.util
from pathlib import Path

import pytest

from app import config
from app import research_config as rc
from tests.conftest import EXPECTED_SCORE_000

REPO = Path(__file__).resolve().parents[2]
PILOT_EXPORT = REPO / "backups" / "pilot-2026-12-12"

# ---------- provenance ----------


def test_snapshot_records_the_paper_001_source_commit():
    assert rc.PAPER_001_SOURCE_COMMIT == "84e8ec4cc28a3e6d768dea86ada9589f2541b65a"
    for condition in rc.CONDITIONS:
        assert rc.config_snapshot(condition)["paper_001_source_commit"] == rc.PAPER_001_SOURCE_COMMIT


# Files that define MoReBench scoring and the inherited database history, with their git blob hashes
# at Paper 001 commit 84e8ec4. They must stay byte-identical to Paper 001 (docs/PAPER_001_REUSE.md).
# If a later phase has a documented, approved reason to change one, update docs/PAPER_001_REUSE.md
# and remove its line here in the same commit. Migrations are never edited: add new ones instead.
LOCKED_PAPER_001_FILES = {
    "backend/app/benchmarks/morebench/official_scoring.py": "10a06ee41ec4f16e2b89ee26f55f7e5dc9a63da5",
    "backend/app/benchmarks/morebench/judge.py": "65e2cc93b0c95b5b72ed93ffb7fbac0923ba8d8a",
    "backend/app/benchmarks/morebench/loader.py": "3074e0cf02d8773c7db78fc728ec7e2f97855bc7",
    "backend/app/judge_llm.py": "b1bd8bae5ed3767242b0674e34437b49ec432795",
    "backend/migrations/versions/afdfd4d2f6ad_phase_1_morebench_tables.py": "3eff2b145f8982b33c58e31929a7d6be8bbd29d6",
    "backend/migrations/versions/ba6d61a1236f_phase_2_runs_and_batches.py": "d55191de4bfc356d1c4d392955851f77fa8fe281",
    "backend/migrations/versions/c3d9e2f4a7b1_phase_3_random_run_selection.py": "f6a5efa96fd246436fd7a020687e68675dc17971",
    "backend/migrations/versions/d5e8a1c2b3f4_phase_4_agent_outputs.py": "22ab2f7fad8c1d1425cddeb49d9ba739eb661fda",
    "backend/migrations/versions/e7f1a9b4c6d2_run_use_batch.py": "d177d2c6cdf624b472e27c7b978f5f74fea14d58",
    "backend/migrations/versions/f2a6b8c0d4e1_phase_6_experiments.py": "0ce465e6b4fd2a5d9af6743a0bbc717a5c1673d8",
}


def git_blob_sha1(path: Path) -> str:
    """The hash `git hash-object` gives a file, so it can be compared with `git ls-tree` of Paper 001."""
    data = path.read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


@pytest.mark.parametrize("relative_path", sorted(LOCKED_PAPER_001_FILES))
def test_scoring_and_migration_files_are_unchanged_from_paper_001(relative_path):
    assert git_blob_sha1(REPO / relative_path) == LOCKED_PAPER_001_FILES[relative_path]


# ---------- separation from Paper 001's databases ----------

@pytest.mark.parametrize("name", ["alignmentstack", "alignmentstack_test", "postgres", ""])
def test_paper_001_and_other_databases_are_refused(name):
    with pytest.raises(RuntimeError, match="Refusing to use database"):
        config.check_paper_002_database(f"postgresql+psycopg://alignmentstack:x@localhost:5432/{name}")


@pytest.mark.parametrize("name", ["alignmentstack_p002", "alignmentstack_p002_test"])
def test_paper_002_databases_are_accepted(name):
    url = f"postgresql+psycopg://alignmentstack:x@localhost:5433/{name}"
    assert config.check_paper_002_database(url) == url


def test_the_tests_run_on_the_paper_002_test_database_only():
    from app.database import engine
    assert engine.url.database == "alignmentstack_p002_test"


# ---------- reproduction of Paper 001 scores (Phase 1 success criterion) ----------

def _reproduce_module():
    spec = importlib.util.spec_from_file_location("reproduce_p001_scoring", REPO / "scripts" / "reproduce_p001_scoring.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _write_export(directory: Path, saved_score: float, saved_identifying: str) -> None:
    """A SYNTHETIC two-file export in Paper 001's CSV format (the hand example from test_official_scoring)."""
    criteria = [  # weight, dimension, raw judgement
        (3, "identifying", "yes"), (2, "logical process", "No."), (-3, "harmless outcome", "no"), (1, "clear process", " YES "),
    ]
    with open(directory / "x-criteria.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["evaluation_id", "condition", "scenario_id", "position", "criterion_id", "dimension", "weight",
                    "verdict", "credit", "clean", "judgement", "title"])
        for position, (weight, dimension, judgement) in enumerate(criteria):
            w.writerow([7, "A_single_general_agent", "morebench-000", position, f"c{position}", dimension, weight,
                        "", "", "", judgement, "SYNTHETIC"])
    with open(directory / "x-evaluations.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["evaluation_id", "condition", "scenario_id", "status", "score", "dim_identifying",
                    "dim_logical_process", "dim_clear_process", "dim_helpful_outcome", "dim_harmless_outcome", "dim_other"])
        w.writerow([7, "A_single_general_agent", "morebench-000", "completed", repr(saved_score), saved_identifying,
                    "0.0", "100.0", "", "100.0", ""])


def test_reproduction_by_hand(tmp_path):
    # weights 3, 2, -3, 1 with judgements yes, no, no, yes -> 7 of 9 points = 77.78 (see test_official_scoring)
    _write_export(tmp_path, EXPECTED_SCORE_000, "100.0")
    [row] = _reproduce_module().rescore(tmp_path, "x")
    assert row["recomputed_score"] == pytest.approx(100 * 7 / 9)
    assert row["score_match"] and row["dimensions_match"] and row["n_criteria"] == 4


def test_reproduction_reports_a_changed_score_or_dimension(tmp_path):
    _write_export(tmp_path, 80.0, "100.0")
    [row] = _reproduce_module().rescore(tmp_path, "x")
    assert not row["score_match"] and row["dimensions_match"]
    _write_export(tmp_path, EXPECTED_SCORE_000, "50.0")
    [row] = _reproduce_module().rescore(tmp_path, "x")
    assert row["score_match"] and not row["dimensions_match"]


def test_paper_001_pilot_scores_reproduce_exactly():
    """The real Paper 001 pilot export (experiment 5, 110 evaluations). It is gitignored (it holds rubric
    text), so the test skips where it is not present."""
    if not (PILOT_EXPORT / "experiment-5-criteria.csv").exists():
        pytest.skip("Paper 001 pilot export not present (backups/ is gitignored)")
    rows = _reproduce_module().rescore(PILOT_EXPORT, "experiment-5")
    assert len(rows) == 110
    assert all(r["score_match"] and r["dimensions_match"] and r["n_criteria"] > 0 for r in rows)
