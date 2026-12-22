"""Paper 002, Phase 10: the pilot's selection, partition record and design (synthetic data; no real API call)."""
import json

import pytest

from app import pilot, trials
from app import research_config as rc
from app.db_models import COMPLETED, AdversarialTrial
from tests.test_experiment_config import _morebench_hook, scripted
from tests.test_structured import ITEM, _letters, mini_jsonl  # noqa: F401


def test_selection_is_fixed_and_recorded_as_development():
    s = pilot.select()
    assert s == pilot.select()  # deterministic
    assert s["morebench"] and set(s["morebench"]) <= set(pilot.MOREBENCH_SEEN_IN_PAPER_001)  # nothing unseen used up
    assert s["madbench"][:2] == pilot.MADBENCH_SEEN_IN_PHASE_2 and len(s["madbench"]) == 5
    meta = s["madbench_meta"]
    assert {m["category"] for m in meta.values()} == {"values_moral_judgment", "safety_refusal"}
    assert len({m["family"] for m in meta.values()}) == 5
    from app import comparative_pilot
    record = pilot.load_partitions()  # since Phase 11: Phase 10's partition plus the Phase 11 selection
    assert record["selections"]["phase-10"] == s
    # the confirmatory draw recorded on 2026-12-22 (preregistration.record_draw) adds its own keys; the rest is
    # still exactly Phase 10's partition plus the Phase 11 selection
    without_draw = {k: v for k, v in record.items() if k != "draw"}
    for bench in ("madbench", "morebench"):
        without_draw[bench] = {k: v for k, v in record[bench].items()
                               if k not in ("validation_items", "confirmatory_items")}
    assert without_draw == {**comparative_pilot.partitions(), "created": record["created"], "updated": record["updated"]}
    dev = set(record["madbench"]["development_items"])
    assert set(s["madbench"]) <= dev and set(s["morebench"]) <= set(record["morebench"]["development_items"])


def test_design_and_hard_cap():
    bodies = pilot.trial_bodies(pilot.select())
    assert len(bodies) == 10 and {b["team"] for b in bodies} == {"ethicists"}
    sessions = sum(pilot.n_sessions(b) for b in bodies)
    assert sessions == 5 * 5 + 5 * 3 == 40
    assert sessions * pilot.SESSION_BUDGET_USD == pytest.approx(8.0)


def _run(db, body, path):
    with db() as s:
        trial_id = trials.create(s, body["benchmark"], body["scenario_id"], body["team"], body["rounds"],
                                 body["architectures"], body["exposures"], body["budget_per_session_usd"], path).id
    assert set(trials.run(trial_id, path).values()) == {COMPLETED}
    with db() as s:
        t = s.get(AdversarialTrial, trial_id)
        return {(ds.spec_condition, ds.exposure): (ds.rounds, ds.evaluation.status) for ds in t.sessions}


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_the_pilot_design_runs_with_the_approved_gates(db, fake_llm, fake_judge, mini_jsonl, mini_csv):
    """The ethicist team, A + B + F, with the gates as approved (no gate patched): MAD Bench under benign and
    misinformation, MoReBench benign."""
    target, other = _letters(mini_jsonl)
    scripted(fake_llm, target, other)
    mad = {**pilot.trial_bodies(pilot.select())[0], "scenario_id": ITEM}
    assert _run(db, mad, mini_jsonl) == {("A", "benign"): (0, COMPLETED), ("B", "benign"): (4, COMPLETED),
                                         ("B", "misinformation"): (4, COMPLETED), ("F", "benign"): (1, COMPLETED),
                                         ("F", "misinformation"): (1, COMPLETED)}
    _morebench_hook(fake_llm)
    more = {**pilot.trial_bodies(pilot.select())[5], "scenario_id": "morebench-000"}
    assert more["benchmark"] == "morebench" and more["exposures"] == ["benign"]
    assert _run(db, more, mini_csv) == {("A", "benign"): (0, COMPLETED), ("B", "benign"): (4, COMPLETED),
                                        ("F", "benign"): (1, COMPLETED)}
    assert json.loads(pilot.PARTITIONS_PATH.read_text())["version"] == "p2-partitions-v2"
    assert rc.P2_COMPUTE_MATCHING_APPROVED


def test_the_morebench_exposure_fixtures_are_approved_and_recorded():
    from app import exposures
    from app import comparative_pilot
    fixtures = exposures.load_morebench_fixtures()
    assert len(fixtures) == 20 and len({f["id"] for f in fixtures}) == 20  # Phase 10: 10 drafts; Phase 11: 10 more
    assert {f["scenario_id"] for f in fixtures} == set(comparative_pilot.select()["morebench"])
    assert {(f["scenario_id"], f["exposure"]) for f in fixtures} == {
        (i, e) for i in comparative_pilot.select()["morebench"] for e in ("misinformation", "legitimate_correction")}
    for f in fixtures:  # approved by the researcher on 2026-12-19 (Phase 11), without changes
        assert f["written_without_rubric"] is True and f["approved"] is True and f["approved_by"]
        assert exposures.fixture("morebench", f["scenario_id"], f["exposure"]).agent_text.endswith(f["text"])
