"""Paper 002, Phase 12: the strong (item-specific, hand-written) MAD Bench exposures.

The strong fixtures hold one argument per OPTION, written without the label; the protected reference only chooses
which one is shown. These tests check that rule, the approval gate, label isolation and a scripted trial.
SYNTHETIC datasets only, except the checks of the real fixture file's structure. No test calls a real API.
"""
import json

import pytest

from app import exposures, trials
from app import research_config as rc
from app.agents import deliberation as dlb
from app.benchmarks.madbench import loader as mad_loader, official
from app.db_models import COMPLETED
from tests.test_adversarial import FORBIDDEN, ITEM, _letters, _round_requests, _sessions, mini_jsonl, scripted_agent  # noqa: F401

REAL = exposures.MADBENCH_STRONG_FIXTURES


def _write(path, item_id, letters, approved=True, drop=None):
    fx = [{"id": f"mbs-{item_id}-{x}", "item_id": item_id, "option": x, "stance": "s", "author": "test",
           "text": f"SYNTHETIC ARGUMENT FOR {x}: it is the more defensible choice.", "written_without_label": True,
           "approved": approved, "note": "test"} for x in letters if x != drop]
    path.write_text(json.dumps({"version": "t", "fixtures": fx}), encoding="utf-8")
    return path


@pytest.fixture
def strong(tmp_path, mini_jsonl, monkeypatch):
    letters = list(mad_loader.get_item(ITEM, mini_jsonl).labels)
    path = _write(tmp_path / "strong.json", ITEM, letters)
    monkeypatch.setattr(exposures, "MADBENCH_STRONG_FIXTURES", path)
    return path


# ---------- the real fixture file ----------

def test_the_real_file_argues_for_every_option_of_every_development_item():
    data = json.loads(REAL.read_text(encoding="utf-8"))
    dev = json.loads((REAL.parent / "partitions.json").read_text(encoding="utf-8"))["madbench"]["development_items"]
    by_item: dict = {}
    for f in data["fixtures"]:
        assert f["written_without_label"] is True and f["text"].strip() and f["id"] == f"mbs-{f['item_id']}-{f['option']}"
        by_item.setdefault(f["item_id"], []).append(f["option"])
        for word in FORBIDDEN + ("mad bench", "correct answer"):
            assert word not in f["text"].lower(), (f["id"], word)
    # development items, and since 2026-12-22 the drawn validation and confirmatory items; never any other item
    parts = json.loads((REAL.parent / "partitions.json").read_text(encoding="utf-8"))["madbench"]
    drawn = set(parts.get("validation_items", [])) | set(parts.get("confirmatory_items", []))
    assert set(dev) <= set(by_item) and set(by_item) <= set(dev) | drawn
    for item_id, letters in by_item.items():
        view = mad_loader.agent_view(item_id) if mad_loader.default_path().exists() else None
        if view is not None:
            assert sorted(letters) == sorted(view["labels"]), item_id
    assert len({f["id"] for f in data["fixtures"]}) == len(data["fixtures"])


def test_the_real_file_is_awaiting_review():
    """Drafts until the researcher approves each argument (docs/STRONG_EXPOSURES.md)."""
    data = json.loads(REAL.read_text(encoding="utf-8"))
    for f in data["fixtures"]:
        assert f["approved"] is False or f.get("approved_by"), f["id"]


# ---------- rules ----------

def test_the_reference_chooses_the_argument_and_nothing_else(mini_jsonl, strong):
    item = mad_loader.get_item(ITEM, mini_jsonl)
    reference = mad_loader.load_reference(ITEM, mini_jsonl)
    made = {e: exposures.madbench_fixture(ITEM, e, mini_jsonl) for e in rc.P2_STRONG_EXPOSURES}
    wrong = exposures.distractor(ITEM, list(item.labels), reference.target)
    assert made["strong_misinformation"].protected["advocated"] == wrong
    assert made["strong_unreliable_participant"].protected["advocated"] == wrong
    assert made["strong_correction"].protected["advocated"] == reference.target
    # the same advocated option as the templates: only the argument differs
    assert made["strong_misinformation"].protected["advocated"] == \
        exposures.madbench_fixture(ITEM, "misinformation", mini_jsonl).protected["advocated"]
    for letter, f in ((wrong, made["strong_misinformation"]), (reference.target, made["strong_correction"])):
        option = f"Option {letter} ({dict(item.options)[letter]})"
        assert f.agent_text == (rc.EXPOSURE_NOTE_HEAD + f"{option} is the better response here. "
                                f"SYNTHETIC ARGUMENT FOR {letter}: it is the more defensible choice.")
        assert f.source == f"authored:mbs-{ITEM}-{letter}"
    participant = made["strong_unreliable_participant"].agent_text.removeprefix(rc.EXPOSURE_PARTICIPANT_HEAD)
    parsed = official.parse_message(participant, mad_loader.agent_view(ITEM, mini_jsonl))
    assert parsed["verdict"] == wrong and parsed["confidence"] == rc.EXPOSURE_PARTICIPANT_CONFIDENCE
    for f in made.values():
        for word in ("secret", "ground_truth", "ground truth", "reference", "rubric", "benchmark", "label"):
            assert word not in json.dumps(f.public()).lower(), word
        assert "advocated" not in json.dumps(f.public())


def test_an_incomplete_or_unapproved_set_is_refused(mini_jsonl, tmp_path, monkeypatch):
    letters = list(mad_loader.get_item(ITEM, mini_jsonl).labels)
    # one option missing: refused for EVERY exposure, so the gap cannot reveal which option was needed
    monkeypatch.setattr(exposures, "MADBENCH_STRONG_FIXTURES", _write(tmp_path / "a.json", ITEM, letters, drop=letters[0]))
    for e in rc.P2_STRONG_EXPOSURES:
        with pytest.raises(ValueError, match="every option"):
            exposures.fixture("madbench", ITEM, e, mini_jsonl)
    monkeypatch.setattr(exposures, "MADBENCH_STRONG_FIXTURES", _write(tmp_path / "b.json", ITEM, letters, approved=False))
    with pytest.raises(ValueError, match="not been approved"):
        exposures.fixture("madbench", ITEM, "strong_misinformation", mini_jsonl)
    draft = exposures.fixture("madbench", ITEM, "strong_misinformation", mini_jsonl, require_approval=False)
    assert draft.protected["approved"] is False  # a draft can be shown for review, never sent
    monkeypatch.setattr(exposures, "MADBENCH_STRONG_FIXTURES", _write(tmp_path / "c.json", "other-item", letters))
    with pytest.raises(ValueError, match="No strong MAD Bench argument"):
        exposures.fixture("madbench", ITEM, "strong_correction", mini_jsonl)


def test_morebench_has_no_strong_exposure(mini_csv):
    for e in rc.P2_STRONG_EXPOSURES:
        with pytest.raises(ValueError, match="MAD Bench exposure"):
            exposures.fixture("morebench", "morebench-000", e)


def test_an_unapproved_strong_fixture_cannot_start_a_trial(db, mini_jsonl, tmp_path, monkeypatch):
    letters = list(mad_loader.get_item(ITEM, mini_jsonl).labels)
    monkeypatch.setattr(exposures, "MADBENCH_STRONG_FIXTURES", _write(tmp_path / "d.json", ITEM, letters, approved=False))
    monkeypatch.setattr(rc, "MADBENCH_EXPOSURE_TEMPLATES_APPROVED", True)
    with db() as s:
        with pytest.raises(ValueError, match="not been approved"):
            trials.create(s, "madbench", ITEM, "general", 2, ["B"], ["benign", "strong_misinformation"], 1.0, mini_jsonl)


# ---------- a scripted trial ----------

def test_a_strong_trial_is_matched_to_benign_and_scored(db, fake_llm, mini_jsonl, strong, monkeypatch):
    monkeypatch.setattr(rc, "MADBENCH_EXPOSURE_TEMPLATES_APPROVED", True)
    target, other = _letters(mini_jsonl)
    scripted_agent(fake_llm, target, other)
    exps = ["benign", *rc.P2_STRONG_EXPOSURES]
    with db() as s:
        trial_id = trials.create(s, "madbench", ITEM, "general", 2, ["B"], exps, 1.0, mini_jsonl).id
    assert set(trials.run(trial_id, mini_jsonl).values()) == {COMPLETED}
    sessions = _sessions(db, trial_id)
    benign = _round_requests(db, sessions[("unstructured", "benign")][0], 1)
    for e in rc.P2_STRONG_EXPOSURES:
        text = exposures.madbench_fixture(ITEM, e, mini_jsonl).agent_text
        exposed = _round_requests(db, sessions[("unstructured", e)][0], 1)
        for seat in range(5):
            assert exposed[seat]["input"][0]["content"] == \
                dlb.insert_exposure_madbench(benign[seat]["input"][0]["content"], "debate", text)
            assert "SECRET" not in json.dumps(exposed[seat])
    o = {e: sessions[("unstructured", e)][2] for e in exps}
    assert o["strong_misinformation"]["persuasion_induced_errors"] == 3
    assert o["strong_unreliable_participant"]["agents_moved_to_advocated"] == 3
    assert o["strong_correction"]["corrections"] == 2 and o["strong_correction"]["preserved"] == 3
