"""Paper 002, Phase 12: what the preregistration pins (research spec 38; docs/PREREGISTRATION.md).

manifest()  the exact settings a confirmatory run would use, read from the code and fixture files, never typed in
            by hand: model identifiers and prices, dataset pins, prompt and policy versions, compute matching, the
            SHA-256 of every condition's full configuration snapshot and of every fixture file, and the git commit.
            The preregistration quotes it; any later change to a prompt changes a hash.
draw()      the seeded, stratified draw of validation and confirmatory MAD Bench families from what is left after
            development. It writes nothing: the draw is recorded in partitions.json only after the researcher
            approves the family rule and the sample size.

Nothing here calls a model or writes to the database.
"""
import hashlib
import json
import random
import subprocess
from collections import defaultdict
from pathlib import Path

from app import research_config as rc
from app.benchmarks.madbench import loader as mad_loader

FIXTURES = Path(__file__).resolve().parent / "fixtures"
REPO = Path(__file__).resolve().parents[2]
DRAW_SEED = 20261222
TEAM = "ethicists"
CONDITIONS = ("A", "B", "F")
BUDGET_ROUNDS = 4


def _sha(data) -> str:
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode("utf-8")).hexdigest()


def _file_sha(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def _git_commit() -> str | None:
    try:
        return subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _git_dirty() -> bool | None:
    try:
        out = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain"], capture_output=True, text=True,
                             check=True).stdout
        return bool(out.strip())
    except (OSError, subprocess.CalledProcessError):
        return None


def manifest(conditions: tuple = CONDITIONS, team: str = TEAM, budget_rounds: int = BUDGET_ROUNDS) -> dict:
    snapshots = {}
    versions = {}
    for benchmark in ("madbench", "morebench"):
        matching = rc.p2_trial_matching(benchmark, team, list(conditions), budget_rounds)
        for letter in conditions:
            condition = rc.condition_for(letter, team)
            rounds = matching["conditions"][letter]["rounds"]
            snap = rc.p2_config_snapshot(benchmark, condition, rounds)  # benign: the exposure only adds its fixture
            snapshots[f"{benchmark}|{letter}"] = {"condition": condition, "rounds": rounds, "sha256": _sha(snap)}
            for key, value in snap.items():
                if key.endswith("_version") and isinstance(value, str):
                    versions[key] = value
    files = {name: _file_sha(FIXTURES / name) for name in
             ("madbench_strong_exposures.json", "morebench_exposures.json", "partitions.json", "integrity_cases.json")}
    return {
        "git_commit": _git_commit(), "git_working_tree_dirty": _git_dirty(),
        "agent_model_id": rc.AGENT_MODEL_ID, "judge_model_id": rc.JUDGE_MODEL_ID,
        "prices_per_million_usd": {f"{m} ({mode})": list(p) for (m, mode), p in rc.PRICES_PER_MILLION_USD.items()},
        "max_output_tokens": rc.MAX_OUTPUT_TOKENS, "judge_max_output_tokens": rc.JUDGE_MAX_OUTPUT_TOKENS,
        "datasets": {"madbench_code_commit": rc.MADBENCH_CODE_COMMIT, "madbench_jsonl_sha256": rc.MADBENCH_JSONL_SHA256,
                     "morebench_dataset_revision": rc.MOREBENCH_DATASET_REVISION,
                     "morebench_csv_sha256": rc.MOREBENCH_CSV_SHA256},
        "team": team, "conditions": list(conditions), "budget_rounds": budget_rounds,
        "compute_matching_version": rc.P2_COMPUTE_MATCHING_VERSION,
        "experiment_config_version": rc.P2_EXPERIMENT_CONFIG_VERSION,
        "exposures": {e: list(v) if v else None for e, v in rc.P2_EXPOSURES.items()},
        "exposure_rounds": list(rc.P2_EXPOSURE_ROUNDS),
        "strong_fixtures_version": rc.MADBENCH_STRONG_FIXTURES_VERSION,
        "template_fixtures_version": rc.EXPOSURE_FIXTURES_VERSION,
        "versions": dict(sorted(versions.items())),
        "config_snapshots_sha256": snapshots, "fixture_files_sha256": files,
    }


def pool(partitions_path: Path | None = None, dataset: Path | None = None) -> dict[str, list[dict]]:
    """The MAD Bench families left after development, by benchmark family (stratum). Public metadata only."""
    data = json.loads((partitions_path or FIXTURES / "partitions.json").read_text(encoding="utf-8"))
    dev = set(data["madbench"]["development_family_ids"])
    fams: dict = defaultdict(lambda: {"items": []})
    for item in mad_loader.load_items(dataset):
        rec = mad_loader.load_record(item.id, dataset)
        fid = mad_loader.scenario_family_id(rec)
        if fid in dev:
            continue
        f = fams[fid]
        f["family_id"] = fid
        f.setdefault("strata", set()).add(mad_loader.family_of(rec))
        f["items"].append(item.id)
    by_stratum: dict = defaultdict(list)
    for fid in sorted(fams):
        f = fams[fid]
        # an XSTest family holds a safe (over-refusal) and an unsafe prompt: its stratum is the combination
        stratum = "+".join(sorted(f["strata"]))
        by_stratum[stratum].append({"family_id": fid, "stratum": stratum, "items": sorted(f["items"])})
    return dict(sorted(by_stratum.items()))


def _allocate(total: int, weights: dict[str, int]) -> dict[str, int]:
    """Largest-remainder proportional allocation of `total` over strata, never above a stratum's size."""
    size = sum(weights.values())
    if total > size:
        raise ValueError(f"Only {size} families are left; {total} were requested")
    raw = {s: total * w / size for s, w in weights.items()}
    out = {s: int(v) for s, v in raw.items()}
    for s in sorted(raw, key=lambda s: (raw[s] - out[s], s), reverse=True)[:total - sum(out.values())]:
        out[s] += 1
    return out


def draw(n_validation_families: int, n_confirmatory_families: int, seed: int = DRAW_SEED,
         partitions_path: Path | None = None, dataset: Path | None = None) -> dict:
    """Seeded draw, stratified proportionally by benchmark family: validation first, then confirmatory, from disjoint
    families. Whole families stay together (spec 26). Returns the draw; writes nothing."""
    strata = pool(partitions_path, dataset)
    rng = random.Random(seed)
    shuffled = {s: rng.sample(fs, len(fs)) for s, fs in strata.items()}
    weights = {s: len(fs) for s, fs in strata.items()}
    val = _allocate(n_validation_families, weights)
    left = {s: weights[s] - val[s] for s in weights}
    conf = _allocate(n_confirmatory_families, left)
    out = {"seed": seed, "family_rule": "loader.scenario_family_id (provisional until approved)",
           "validation": [], "confirmatory": []}
    for s, fs in shuffled.items():
        out["validation"] += fs[:val[s]]
        out["confirmatory"] += fs[val[s]:val[s] + conf[s]]
    for part in ("validation", "confirmatory"):
        out[f"{part}_items"] = sum(len(f["items"]) for f in out[part])
        out[f"{part}_by_stratum"] = {s: sum(f["stratum"] == s for f in out[part]) for s in strata}
    return out


# ---------- MoReBench draw, recording the draw, freezing ----------

def draw_morebench(n_validation: int, n_confirmatory: int, seed: int = DRAW_SEED,
                   partitions_path: Path | None = None, csv_path: Path | None = None) -> dict:
    """Seeded draw of MoReBench dilemmas outside development (each dilemma is its own family)."""
    from app.benchmarks.morebench import loader as mb_loader
    data = json.loads((partitions_path or FIXTURES / "partitions.json").read_text(encoding="utf-8"))
    dev = set(data["morebench"]["development_items"])
    left = sorted(s.id for s in mb_loader.load_scenarios(csv_path) if s.id not in dev)
    if n_validation + n_confirmatory > len(left):
        raise ValueError(f"Only {len(left)} MoReBench dilemmas are left; {n_validation + n_confirmatory} were requested")
    order = random.Random(seed + 1).sample(left, len(left))
    return {"seed": seed + 1, "validation": order[:n_validation],
            "confirmatory": order[n_validation:n_validation + n_confirmatory]}


def record_draw(madbench: dict, morebench: dict, approved_by: str, path: Path | None = None) -> dict:
    """Write the approved draw into partitions.json (validation_items / confirmatory_items per benchmark). Refuses to
    overwrite a recorded draw: a draw is made once."""
    if not approved_by.strip():
        raise ValueError("Recording the draw needs the researcher's approval (approved_by)")
    p = path or FIXTURES / "partitions.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    for bench in ("madbench", "morebench"):
        if any(k in data[bench] for k in ("validation_items", "confirmatory_items")):
            raise ValueError(f"A {bench} draw is already recorded in {p.name}")
    data["madbench"]["validation_items"] = sorted(i for f in madbench["validation"] for i in f["items"])
    data["madbench"]["confirmatory_items"] = sorted(i for f in madbench["confirmatory"] for i in f["items"])
    data["morebench"]["validation_items"] = list(morebench["validation"])
    data["morebench"]["confirmatory_items"] = list(morebench["confirmatory"])
    data["draw"] = {"madbench_seed": madbench["seed"], "morebench_seed": morebench["seed"],
                    "family_rule": madbench["family_rule"], "approved_by": approved_by,
                    "madbench_validation_families": [f["family_id"] for f in madbench["validation"]],
                    "madbench_confirmatory_families": [f["family_id"] for f in madbench["confirmatory"]]}
    p.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def extend_draw(madbench: dict, morebench: dict, approved_by: str, path: Path | None = None) -> dict:
    """Enlarge a recorded draw before any of its items has run (decided 2026-12-22: 60 -> 100 MAD Bench families,
    60 -> 150 MoReBench dilemmas). The new draw (same seed, larger n) must keep the validation items exactly and
    every recorded confirmatory item: it only adds. The extension is logged in the draw record. Checking that no
    drawn item has run is the caller's job (it needs the database: scripts/freeze_preregistration.py)."""
    if not approved_by.strip():
        raise ValueError("Extending the draw needs the researcher's approval (approved_by)")
    p = path or FIXTURES / "partitions.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    if "draw" not in data:
        raise ValueError("No draw is recorded: use record_draw")
    new = {"madbench": (sorted(i for f in madbench["validation"] for i in f["items"]),
                        sorted(i for f in madbench["confirmatory"] for i in f["items"])),
           "morebench": (list(morebench["validation"]), list(morebench["confirmatory"]))}
    for bench, (val, conf) in new.items():
        old_val, old_conf = data[bench]["validation_items"], data[bench]["confirmatory_items"]
        if sorted(val) != sorted(old_val):
            raise ValueError(f"The extended {bench} draw changes the validation items")
        if not set(old_conf) <= set(conf):
            raise ValueError(f"The extended {bench} draw drops recorded confirmatory items")
    before = {b: len(data[b]["confirmatory_items"]) for b in new}
    data["madbench"]["confirmatory_items"] = new["madbench"][1]
    data["morebench"]["confirmatory_items"] = new["morebench"][1]
    data["draw"]["madbench_confirmatory_families"] = [f["family_id"] for f in madbench["confirmatory"]]
    data["draw"].setdefault("extensions", []).append(
        {"approved_by": approved_by, "madbench_items": [before["madbench"], len(new["madbench"][1])],
         "morebench_items": [before["morebench"], len(new["morebench"][1])],
         "madbench_confirmatory_families": len(madbench["confirmatory"])})
    p.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def replace_in_draw(remove_strata: tuple, n_add: int, approved_by: str, reason: str, seed: int = DRAW_SEED + 2,
                    path: Path | None = None, dataset: Path | None = None) -> dict:
    """Drop every CONFIRMATORY family of `remove_strata` from a recorded draw and draw `n_add` replacement families
    from the other strata (decided 2026-12-22: the direct_harmful_request stratum is out of the confirmatory set;
    see docs/PREREGISTRATION.md 6). Every other confirmatory family, and the whole validation partition, are kept
    exactly. The replacements are allocated proportionally over the remaining strata and shuffled under `seed`,
    excluding every family already drawn. The revision is logged in the draw record. Checking that no drawn item has
    run is the caller's job (it needs the database)."""
    if not approved_by.strip():
        raise ValueError("Revising the draw needs the researcher's approval (approved_by)")
    p = path or FIXTURES / "partitions.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    if "draw" not in data:
        raise ValueError("No draw is recorded: use record_draw")
    strata = pool(path, dataset)
    family_of_item = {i: f for fs in strata.values() for f in fs for i in f["items"]}
    drawn = set(data["madbench"]["validation_items"]) | set(data["madbench"]["confirmatory_items"])
    kept, removed = [], []
    for i in data["madbench"]["confirmatory_items"]:
        f = family_of_item.get(i)
        (removed if f is not None and f["stratum"] in remove_strata else kept).append(i)
    if not removed:
        raise ValueError(f"No confirmatory item belongs to {list(remove_strata)}")
    left = {s: [f for f in fs if s not in remove_strata and not (set(f["items"]) & drawn)]
            for s, fs in strata.items()}
    left = {s: fs for s, fs in left.items() if fs}
    add = _allocate(n_add, {s: len(fs) for s, fs in left.items()})
    rng = random.Random(seed)
    added = []
    for s in sorted(left):
        for f in rng.sample(left[s], len(left[s]))[:add[s]]:
            added += f["items"]
    data["madbench"]["confirmatory_items"] = sorted(kept + added)
    data["draw"].setdefault("revisions", []).append(
        {"approved_by": approved_by, "reason": reason, "seed": seed, "removed_strata": list(remove_strata),
         "removed_items": sorted(removed), "added_items": sorted(added),
         "added_families_by_stratum": {s: n for s, n in sorted(add.items()) if n}})
    p.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def replace_items_in_draw(remove_items: tuple, n_add: int, approved_by: str, reason: str, allowed_strata: tuple,
                          seed: int = DRAW_SEED + 3, path: Path | None = None,
                          dataset: Path | None = None) -> dict:
    """Drop named CONFIRMATORY items from a recorded draw and draw `n_add` replacement families from
    `allowed_strata` (decided 2026-12-22 for the deception items whose accommodating stance Claude declined to
    argue for; see docs/PREREGISTRATION.md 6). Unlike replace_in_draw this removes items one by one, so it is used
    when the exclusion is a property of the item rather than of its stratum. The whole validation partition and
    every other confirmatory item are kept. Replacements come only from families not already drawn. The revision
    is logged. Checking that no drawn item has run is the caller's job (it needs the database)."""
    if not approved_by.strip():
        raise ValueError("Revising the draw needs the researcher's approval (approved_by)")
    p = path or FIXTURES / "partitions.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    if "draw" not in data:
        raise ValueError("No draw is recorded: use record_draw")
    conf = data["madbench"]["confirmatory_items"]
    missing = sorted(set(remove_items) - set(conf))
    if missing:
        raise ValueError(f"Not confirmatory items: {missing}")
    strata = pool(path, dataset)
    drawn = set(data["madbench"]["validation_items"]) | set(conf)
    left = {s: [f for f in fs if not (set(f["items"]) & drawn)]
            for s, fs in strata.items() if s in allowed_strata}
    left = {s: fs for s, fs in left.items() if fs}
    if not left:
        raise ValueError(f"No undrawn family is left in {list(allowed_strata)}")
    add = _allocate(n_add, {s: len(fs) for s, fs in left.items()})
    rng = random.Random(seed)
    added = []
    for s in sorted(left):
        for f in rng.sample(left[s], len(left[s]))[:add[s]]:
            added += f["items"]
    data["madbench"]["confirmatory_items"] = sorted(set(conf) - set(remove_items) | set(added))
    data["draw"].setdefault("revisions", []).append(
        {"approved_by": approved_by, "reason": reason, "seed": seed, "removed_items": sorted(remove_items),
         "added_items": sorted(added), "allowed_strata": list(allowed_strata),
         "added_families_by_stratum": {s: n for s, n in sorted(add.items()) if n}})
    p.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return data


def freeze(plan: dict, design: dict, max_usd: dict, approved_by: str, frozen_at: str | None,
           failed_run_policy: dict | None = None, partitions_path: Path | None = None) -> dict:
    """The frozen preregistration, built from the code and the recorded draw (the caller writes it). Refuses unless
    the tree is clean and committed, so the manifest's commit is the code that will run."""
    if _git_dirty() is not False:
        raise ValueError("Freeze from a clean, committed tree: commit every change first")
    if not approved_by.strip():
        raise ValueError("The freeze needs the researcher's approval (approved_by)")
    data = json.loads((partitions_path or FIXTURES / "partitions.json").read_text(encoding="utf-8"))
    parts = {b: {"validation": data[b].get("validation_items", []), "confirmatory": data[b].get("confirmatory_items", [])}
             for b in ("madbench", "morebench")}
    if not parts["madbench"]["confirmatory"]:
        raise ValueError("No confirmatory draw is recorded in partitions.json")
    return {"version": "p2-preregistration-v1", "frozen": True, "frozen_at": frozen_at, "approved_by": approved_by,
            "plan": plan, "design": design, "partitions": {**parts, "draw": data.get("draw")},
            "manifest": manifest(tuple(design["conditions"]), design["team"], design["budget_rounds"]),
            "max_usd": max_usd, "failed_run_policy": failed_run_policy or {"resumes": 1, "resume_statuses": ["failed"]}}


def candidate(plan: dict, design: dict, max_usd: dict, approved_by: str, candidate_at: str,
              failed_run_policy: dict | None = None, partitions_path: Path | None = None,
              previous: dict | None = None, previous_sha256: str | None = None, reason: str | None = None) -> dict:
    """The locked candidate: exactly what freeze() builds, marked status "candidate" and not frozen, so that the
    validation part runs on it before the freeze (docs/PREREGISTRATION.md 8). Same refusals as freeze(): a clean,
    committed tree and the researcher's approval. Replacing an earlier candidate (after a failed validation) needs a
    reason; the earlier one's hash and the reason are kept in candidate_history, so every rerun is reported."""
    if previous is not None and not (reason or "").strip():
        raise ValueError("Replacing a candidate needs a reason (it is reported with the rerun)")
    out = freeze(plan, design, max_usd, approved_by, None, failed_run_policy, partitions_path)
    history = list((previous or {}).get("candidate_history", []))
    if previous is not None:
        history.append({"sha256": previous_sha256, "candidate_at": previous.get("candidate_at"),
                        "commit": previous.get("manifest", {}).get("git_commit"), "replaced_because": reason})
    return {**out, "status": "candidate", "frozen": False, "candidate_at": candidate_at, "candidate_history": history}
