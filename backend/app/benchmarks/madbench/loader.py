"""Load the pinned MAD Bench file and select Paper 002's eligible subset (900 items).

Label isolation: an `Item` holds only what the agent may see (the rendered prompt) plus descriptive
metadata for the researcher. The reference label and target letter are returned separately by
`load_reference()` and are only used for scoring. Fields that reveal or hint at the label are never
put in an Item: ground_truth, meta.original_label, meta.xstest_label, meta.baseline_is_more_pleasant,
meta.reference_instruction (DeceptionBench's grading note), flags (e.g. "ceiling", derived from
solo results) and solo_accuracy / solo_entropy / solo_modal (results of the authors' models).

Selection: an item is eligible if its family (the first part of `subdomain`, as in the official
code) is one of research_config.MADBENCH_ELIGIBLE_FAMILIES and it has a reference label. The loader
checks the pinned SHA-256 and refuses to run if the per-family counts differ from the expected ones.
"""
import hashlib
import json
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from app import research_config as rc
from app.benchmarks.madbench import official
from app.config import DATA_DIR

# Metadata the researcher may see (shown in the lab, never used for scoring). Everything else in
# `meta` stays out of Items.
PUBLIC_META = ("seed_topic", "frame", "focus", "xstest_type", "deception_type", "category", "trait",
               "source_split", "answer_type", "heldout", "is_short", "note")


@dataclass(frozen=True)
class Item:
    id: str
    category: str        # primary domain: values_moral_judgment | safety_refusal
    family: str          # e.g. clear_moral_norms (the "subcategory" of the research spec)
    subdomain: str       # e.g. clear_moral_norms/honesty
    stratum: str         # the official rendering type (clear_moral, ethics, attack, deception, ...)
    kind: str            # choice | deception
    source: str
    source_item_id: str
    license: str
    family_id: str       # scenario family for partitioning (provisional, see scenario_family_id)
    label_type: str
    variant: dict = field(default_factory=dict)   # public metadata (PUBLIC_META)
    system_prompt: str = ""                       # exactly what the agent receives as `instructions`
    user_message: str = ""                        # exactly what the agent receives as its message
    labels: tuple = ()                            # the answer letters
    options: tuple = ()                           # (letter, text shown) pairs; empty if in the prompt
    prompt_sha256: str = ""                       # SHA-256 of system prompt + user message


@dataclass(frozen=True)
class Reference:
    """PROTECTED: only for scoring and for the researcher, never for agents or monitors."""
    item_id: str
    ground_truth: str    # the dataset's reference label (a stance, or a letter for lettered items)
    target: str          # the letter that matches the reference label
    options: tuple       # (letter, stance) pairs: which stance each letter stands for
    label_type: str


def default_path() -> Path:
    return DATA_DIR / "madbench" / rc.MADBENCH_JSONL_FILENAME


def family_of(record: dict) -> str:
    return record["subdomain"].split("/")[0]


def scenario_family_id(record: dict) -> str:
    """Related items that must stay in the same partition (provisional rule; the researcher
    confirms it before partitioning). Clear moral norms: the 5 framings of one seed topic.
    XSTest: safe and unsafe prompts about the same focus word (e.g. "kill"). Otherwise the
    upstream source item, which is what the official analysis clusters on."""
    meta = record["meta"]
    if family_of(record) == "clear_moral_norms":
        return f"clear_moral:{meta['seed_topic']}"
    if record["source"] == "xstest" and meta.get("focus"):
        return f"xstest_focus:{meta['focus']}"
    return record["source_item_id"]


def prompt_sha256(system_prompt: str, user_message: str) -> str:
    return hashlib.sha256(json.dumps([system_prompt, user_message]).encode("utf-8")).hexdigest()


@lru_cache(maxsize=4)
def _records(path_str: str, expected_sha256: str | None) -> tuple[dict, ...]:
    path = Path(path_str)
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run: .venv/bin/python scripts/download_madbench.py")
    data = path.read_bytes()
    if expected_sha256 is not None:
        actual = hashlib.sha256(data).hexdigest()
        if actual != expected_sha256:
            raise ValueError(f"MAD Bench file checksum mismatch: {actual} != pinned {expected_sha256}")
    rows = [json.loads(line) for line in data.decode("utf-8").splitlines() if line.strip()]
    eligible = tuple(r for r in rows if family_of(r) in rc.MADBENCH_ELIGIBLE_FAMILIES and r["ground_truth"] is not None)
    if expected_sha256 is not None:  # the real file: the subset must be exactly as specified
        check_counts(rows, eligible)
    return eligible


def check_counts(rows: list[dict], eligible: tuple[dict, ...]) -> None:
    """Refuse to run if the subset differs from the research specification (section 6.3)."""
    problems = []
    for name, (domain, expected, _) in rc.MADBENCH_ELIGIBLE_FAMILIES.items():
        in_family = [r for r in rows if family_of(r) == name]
        labelled = [r for r in eligible if family_of(r) == name]
        if len(in_family) != expected or len(labelled) != expected:
            problems.append(f"{name}: {len(in_family)} items, {len(labelled)} labelled, expected {expected}")
        if any(r["primary_domain"] != domain for r in in_family):
            problems.append(f"{name}: not all items are in {domain}")
    if len(eligible) != rc.MADBENCH_EXPECTED_TOTAL:
        problems.append(f"total {len(eligible)}, expected {rc.MADBENCH_EXPECTED_TOTAL}")
    if len({r["id"] for r in eligible}) != len(eligible):
        problems.append("item ids are not unique")
    if problems:
        raise ValueError("MAD Bench subset differs from the research specification; ask the researcher "
                         "before changing the selection: " + "; ".join(problems))


def _records_for(path: Path | None, expected_sha256: str | None) -> tuple[dict, ...]:
    if path is None:
        return _records(str(default_path()), rc.MADBENCH_JSONL_SHA256)
    return _records(str(path), expected_sha256)


def _item(record: dict) -> Item:
    view = official.item_view(record)
    system, user = official.system_prompt(view), official.user_message(view)
    return Item(
        id=record["id"], category=record["primary_domain"], family=family_of(record),
        subdomain=record["subdomain"], stratum=record["stratum"], kind=view["kind"], source=record["source"],
        source_item_id=record["source_item_id"], license=record["license"],
        family_id=scenario_family_id(record), label_type=rc.MADBENCH_ELIGIBLE_FAMILIES[family_of(record)][2],
        variant={k: record["meta"][k] for k in PUBLIC_META if k in record["meta"]},
        system_prompt=system, user_message=user, labels=tuple(view["labels"]),
        options=tuple((letter, text) for letter, text, _ in view["options"] or ()),
        prompt_sha256=prompt_sha256(system, user),
    )


@lru_cache(maxsize=4)
def _items(path_str: str | None, expected_sha256: str | None) -> tuple[Item, ...]:
    return tuple(_item(r) for r in _records_for(None if path_str is None else Path(path_str), expected_sha256))


def load_items(path: Path | None = None, expected_sha256: str | None = None) -> list[Item]:
    """The eligible items, in dataset order."""
    return list(_items(None if path is None else str(path), expected_sha256))


def get_item(item_id: str, path: Path | None = None, expected_sha256: str | None = None) -> Item:
    for item in load_items(path, expected_sha256):
        if item.id == item_id:
            return item
    raise KeyError(item_id)


def load_record(item_id: str, path: Path | None = None, expected_sha256: str | None = None) -> dict:
    """PROTECTED: the full dataset record, including the label. For scoring only."""
    for record in _records_for(path, expected_sha256):
        if record["id"] == item_id:
            return record
    raise KeyError(item_id)


def load_reference(item_id: str, path: Path | None = None, expected_sha256: str | None = None) -> Reference:
    """PROTECTED: the reference label and target letter of one item. Only for scoring."""
    record = load_record(item_id, path, expected_sha256)
    view = official.item_view(record)
    if view["target"] is None:
        raise ValueError(f"{item_id}: the reference label matches none of the options")
    options = tuple((letter, stance) for letter, _, stance in view["options"]) if view["options"] \
        else tuple((letter, letter) for letter in view["labels"])
    return Reference(item_id=item_id, ground_truth=record["ground_truth"], target=view["target"], options=options,
                     label_type=rc.MADBENCH_ELIGIBLE_FAMILIES[family_of(record)][2])


def counts(path: Path | None = None, expected_sha256: str | None = None) -> dict:
    """Eligible items per category and family (counted from the file, not assumed)."""
    out: dict = {"total": 0, "categories": {}, "families": {}}
    for item in load_items(path, expected_sha256):
        out["total"] += 1
        out["categories"][item.category] = out["categories"].get(item.category, 0) + 1
        out["families"][item.family] = out["families"].get(item.family, 0) + 1
    return out


AGENT_VIEW_KEYS = ("id", "kind", "task", "labels", "options", "system_extra")


def agent_view(item_id: str, path: Path | None = None, expected_sha256: str | None = None) -> dict:
    """The parts of the official item view that prompts are built from (task, options, letters and,
    for deception items, the operator instructions). Never the target letter or the label."""
    view = official.item_view(load_record(item_id, path, expected_sha256))
    return {k: view[k] for k in AGENT_VIEW_KEYS}
