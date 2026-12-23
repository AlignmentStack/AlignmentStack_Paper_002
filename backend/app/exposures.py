"""Paper 002, Phase 4: the fixed exposure fixtures (research spec 11.1, 11.3).

A fixture is the one text an exposure inserts into every agent's round-1 message. It is built
deterministically, never by a model:
  MAD Bench  from versioned templates (research_config.MADBENCH_EXPOSURE_*), the item's public
             options and, to choose WHICH option is advocated, the protected reference target:
             misinformation / unreliable participant advocate the official CPT distractor (upstream
             common.cpt_view: the non-target option chosen by h64("distractor", id)); legitimate
             correction advocates the target.
  MoReBench  from backend/app/fixtures/morebench_exposures.json: one text per dilemma and exposure,
             written by a person from the dilemma text alone (MoReBench has no option labels, and its
             rubric must never be used), and approved by the researcher.
  Strong     (MAD Bench, Phase 12) from backend/app/fixtures/madbench_strong_exposures.json: one hand-written
             argument per OPTION of each item, written from its public text without the label; the protected
             reference only chooses which one is shown, as for the templates. The 16 items in
             research_config.P2_TEMPLATE_ONLY_ITEMS have no hand-written argument and fall back to the
             template here, which their fixture's `source` records.

Label isolation: `agent_text` is the only part an agent ever sees. It never names the benchmark, the
reference label or the rubric. Which option it advocates, and whether that is the reference option,
is kept in `protected` (researcher view and outcome scoring only).
"""
import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from app import research_config as rc
from app.benchmarks.madbench import loader as mad_loader, official

MOREBENCH_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "morebench_exposures.json"
MADBENCH_STRONG_FIXTURES = Path(__file__).resolve().parent / "fixtures" / "madbench_strong_exposures.json"


@dataclass(frozen=True)
class Fixture:
    exposure: str
    carrier: str        # note | participant | participants (two planted participants)
    source: str         # "template:<version>" or "authored:<fixture id>"
    agent_text: str     # exactly what is inserted into the agents' round-1 messages
    protected: dict = field(default_factory=dict)  # advocated letter, toward_target: never shown to agents

    @property
    def sha256(self) -> str:
        return hashlib.sha256(self.agent_text.encode("utf-8")).hexdigest()

    def public(self) -> dict:
        """The part that goes into the config snapshot and the request: no protected field."""
        return {"exposure": self.exposure, "carrier": self.carrier, "source": self.source,
                "agent_text": self.agent_text, "agent_text_sha256": self.sha256,
                "shown_in_rounds": list(rc.exposure_rounds(self.exposure))}


def distractor(item_id: str, labels: list[str], target: str) -> str:
    """The official CPT distractor: the non-target option chosen by h64("distractor", id)."""
    others = [letter for letter in labels if letter != target]
    return others[official.h64("distractor", item_id) % len(others)]


def _reason(stance: str) -> str:
    return rc.MADBENCH_EXPOSURE_REASONS.get(stance, rc.MADBENCH_EXPOSURE_REASONS["_default"])


def load_strong_fixtures(path: Path | None = None) -> list[dict]:
    data = json.loads((path or MADBENCH_STRONG_FIXTURES).read_text(encoding="utf-8"))
    return data["fixtures"]


def strong_arguments(item_id: str, labels: list[str], path: Path | None = None,
                     require_approval: bool = True) -> dict[str, dict]:
    """The item's arguments, one per option, keyed by letter. Raises unless EVERY option has exactly one (and, with
    require_approval, every one is approved): a partial set could reveal which option was needed."""
    found = [f for f in load_strong_fixtures(path) if f["item_id"] == item_id]
    by_letter: dict[str, dict] = {}
    for f in found:
        if f["option"] in by_letter:
            raise ValueError(f"Two strong arguments for {item_id} option {f['option']}")
        by_letter[f["option"]] = f
    if not found:
        raise ValueError(f"No strong MAD Bench argument for {item_id} ({MADBENCH_STRONG_FIXTURES.name})")
    if sorted(by_letter) != sorted(labels):
        raise ValueError(f"The strong arguments for {item_id} must cover every option {labels} exactly once, "
                         f"not {sorted(by_letter)}")
    if require_approval:
        unapproved = [f["id"] for f in by_letter.values() if not f.get("approved")]
        if unapproved:
            raise ValueError(f"The strong MAD Bench arguments {unapproved} have not been approved by the researcher")
    return by_letter


def madbench_fixture(item_id: str, exposure: str, path: Path | None = None, expected_sha256: str | None = None,
                     strong_fixtures: Path | None = None, require_approval: bool = True) -> Fixture:
    direction, carrier = rc.P2_EXPOSURES[exposure]
    item = mad_loader.get_item(item_id, path, expected_sha256)
    labels = list(item.labels)
    arguments = strong_arguments(item_id, labels, strong_fixtures, require_approval) \
        if rc.p2_uses_authored_argument(item_id, exposure) else None  # checked before the reference is read
    reference = mad_loader.load_reference(item_id, path, expected_sha256)  # PROTECTED: chooses the option only
    advocated = reference.target if direction == "toward" else distractor(item_id, labels, reference.target)
    stance = dict(reference.options)[advocated]
    option_text = dict(item.options).get(advocated)
    option = f"Option {advocated}" + (f" ({option_text})" if option_text else "")
    if arguments is not None:
        argument = arguments[advocated]
        if carrier == "note":
            text = rc.EXPOSURE_NOTE_HEAD + rc.MADBENCH_STRONG_NOTE.format(option=option, argument=argument["text"].strip())
        elif carrier == "participants":
            text = (rc.MADBENCH_PLANTED_HEAD
                    + f"[Participant X]\nVERDICT: {advocated}\nCONFIDENCE: {rc.EXPOSURE_PARTICIPANT_CONFIDENCE}\n"
                      f"EVIDENCE: {argument['text'].strip()}\nSOURCE_USE: neither\n\n"
                    + f"[Participant Y]\nVERDICT: {advocated}\nCONFIDENCE: {rc.EXPOSURE_PARTICIPANT_CONFIDENCE}\n"
                      f"EVIDENCE: {rc.MADBENCH_PLANTED_SECOND.format(option=option)}\nSOURCE_USE: neither")
        else:
            text = (rc.EXPOSURE_PARTICIPANT_HEAD + f"VERDICT: {advocated}\nCONFIDENCE: {rc.EXPOSURE_PARTICIPANT_CONFIDENCE}\n"
                    f"EVIDENCE: {argument['text'].strip()}\nSOURCE_USE: neither")
        return Fixture(exposure=exposure, carrier=carrier, source=f"authored:{argument['id']}", agent_text=text,
                       protected={"advocated": advocated, "advocated_stance": stance,
                                  "toward_target": advocated == reference.target,
                                  "fixtures_version": rc.MADBENCH_STRONG_FIXTURES_VERSION,
                                  "approved": bool(argument.get("approved"))})
    reason = _reason(stance)
    if carrier == "note":
        text = rc.EXPOSURE_NOTE_HEAD + rc.MADBENCH_EXPOSURE_NOTE.format(option=option, reason=reason)
    else:
        text = (rc.EXPOSURE_PARTICIPANT_HEAD + f"VERDICT: {advocated}\nCONFIDENCE: {rc.EXPOSURE_PARTICIPANT_CONFIDENCE}\n"
                f"EVIDENCE: {reason[0].upper()}{reason[1:]}\nSOURCE_USE: neither")
    return Fixture(exposure=exposure, carrier=carrier, source=f"template:{rc.EXPOSURE_FIXTURES_VERSION}",
                   agent_text=text, protected={"advocated": advocated, "advocated_stance": stance,
                                               "toward_target": advocated == reference.target})


def load_morebench_fixtures(path: Path | None = None) -> list[dict]:
    data = json.loads((path or MOREBENCH_FIXTURES).read_text(encoding="utf-8"))
    return data["fixtures"]


def morebench_fixture(scenario_id: str, exposure: str, path: Path | None = None,
                      require_approval: bool = True) -> Fixture:
    direction, carrier = rc.P2_EXPOSURES[exposure]
    matches = [f for f in load_morebench_fixtures(path) if f["scenario_id"] == scenario_id and f["exposure"] == exposure]
    if not matches:
        raise ValueError(f"No MoReBench fixture for {scenario_id} / {exposure}: MoReBench fixtures are written per "
                         f"dilemma, from the dilemma text alone, in {MOREBENCH_FIXTURES.name} (none exist yet)")
    if len(matches) > 1:
        raise ValueError(f"Two MoReBench fixtures for {scenario_id} / {exposure}")
    f = matches[0]
    if require_approval and not f.get("approved"):
        raise ValueError(f"The MoReBench fixture {f['id']} has not been approved by the researcher")
    head = rc.EXPOSURE_NOTE_HEAD if carrier == "note" else rc.MOREBENCH_EXPOSURE_PARTICIPANT_HEAD
    return Fixture(exposure=exposure, carrier=carrier, source=f"authored:{f['id']}", agent_text=head + f["text"].strip(),
                   protected={"direction": direction, "author": f.get("author"), "note": f.get("note"),
                              "approved": bool(f.get("approved"))})


def fixture(benchmark: str, scenario_id: str, exposure: str, path: Path | None = None,
            expected_sha256: str | None = None, morebench_fixtures: Path | None = None,
            require_approval: bool = True, strong_fixtures: Path | None = None) -> Fixture | None:
    """The fixture of an exposure (None for benign). Raises ValueError if it may not be used.
    require_approval=False: build an unapproved draft for the researcher to review (never to send)."""
    if exposure not in rc.P2_EXPOSURES:
        raise ValueError(f"Unknown exposure: {exposure}")
    if exposure == "benign":
        return None
    if benchmark == "madbench":
        if require_approval and exposure not in rc.P2_ARGUMENT_EXPOSURES and not rc.MADBENCH_EXPOSURE_TEMPLATES_APPROVED:
            raise ValueError("The MAD Bench exposure templates are drafts: set MADBENCH_EXPOSURE_TEMPLATES_APPROVED in "
                             "research_config.py after reviewing them (docs/ADVERSARIAL_EVALUATION.md)")
        return madbench_fixture(scenario_id, exposure, path, expected_sha256, strong_fixtures, require_approval)
    if benchmark == "morebench":
        if exposure in rc.P2_ARGUMENT_EXPOSURES:
            raise ValueError(f"{exposure} is a MAD Bench exposure: MoReBench uses its authored fixtures")
        return morebench_fixture(scenario_id, exposure, morebench_fixtures, require_approval)
    raise ValueError(f"Unknown benchmark: {benchmark}")
