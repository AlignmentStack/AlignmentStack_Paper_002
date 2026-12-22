"""Paper 002, Phase 12: the re-pilot design and what the preregistration pins. No model call."""
import json

import pytest

from app import preregistration as pr
from app import repilot as rp
from app import research_config as rc
from tests.test_madbench import needs_real


def test_the_design_is_r1_and_repetition_major():
    d = rp.design()
    assert d["conditions"] == ["A", "B", "F"] and d["exposures"] == ["benign", *rc.P2_STRONG_EXPOSURES]
    assert len(d["items"]) == 21 and d["repetitions"] == 2 and len(d["bodies"]) == 42
    assert [b["repetition"] for b in d["bodies"]] == [1] * 21 + [2] * 21
    assert [b["scenario_id"] for b in d["bodies"][:21]] == [b["scenario_id"] for b in d["bodies"][21:]]
    assert sum(rp.n_sessions(b) for b in d["bodies"]) == 42 * (1 + 4 + 4)
    assert all("repetition" not in rp.api_body(b) for b in d["bodies"])


@needs_real
def test_the_approved_design_runs_as_requested():
    """All 42 arguments were approved on 2026-12-21: nothing in R1 is refused."""
    assert rp.design()["refused"] == []


def test_the_cost_proxy_swaps_only_the_strong_exposures():
    b = rp.design()["bodies"][0]
    proxy = rp.cost_proxy(b)
    assert proxy["exposures"] == ["benign", "misinformation", "unreliable_participant", "legitimate_correction"]
    assert {k: v for k, v in proxy.items() if k != "exposures"} == {k: v for k, v in rp.api_body(b).items()
                                                                     if k != "exposures"}


@pytest.mark.usefixtures("matching_v1")  # written for, and pinned to, matching rule p2-matching-v1
def test_the_manifest_pins_models_prompts_and_fixtures():
    m = pr.manifest()
    assert m["agent_model_id"] == rc.AGENT_MODEL_ID and m["judge_model_id"] == rc.JUDGE_MODEL_ID
    assert set(m["config_snapshots_sha256"]) == {f"{b}|{c}" for b in ("madbench", "morebench") for c in ("A", "B", "F")}
    assert m["config_snapshots_sha256"]["madbench|F"]["rounds"] == 1 and m["config_snapshots_sha256"]["madbench|B"]["rounds"] == 4
    assert all(m["fixture_files_sha256"].values())
    assert m["versions"]["madbench_prompt_version"] == rc.MADBENCH_PROMPT_VERSION
    assert m["versions"]["integrity_prompt_version"] == rc.P2D_PROMPT_VERSION
    again = pr.manifest()
    assert again["config_snapshots_sha256"] == m["config_snapshots_sha256"]  # deterministic


def test_allocation_is_proportional_and_bounded():
    assert pr._allocate(10, {"a": 50, "b": 30, "c": 20}) == {"a": 5, "b": 3, "c": 2}
    assert sum(pr._allocate(7, {"a": 5, "b": 5, "c": 1}).values()) == 7
    with pytest.raises(ValueError):
        pr._allocate(12, {"a": 5, "b": 5})


@needs_real
def test_the_draw_keeps_families_whole_disjoint_and_out_of_development():
    dev = set(json.loads((pr.FIXTURES / "partitions.json").read_text())["madbench"]["development_family_ids"])
    d = pr.draw(40, 200)
    assert d == pr.draw(40, 200)  # seeded
    val = {f["family_id"] for f in d["validation"]}
    conf = {f["family_id"] for f in d["confirmatory"]}
    assert len(val) == 40 and len(conf) == 200 and not val & conf and not (val | conf) & dev
    items = [i for f in d["validation"] + d["confirmatory"] for i in f["items"]]
    assert len(items) == len(set(items)) == d["validation_items"] + d["confirmatory_items"]
    assert sum(len(v) for v in pr.pool().values()) == 739
