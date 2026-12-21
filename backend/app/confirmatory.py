"""Paper 002, Phase 13: execute the frozen protocol (research spec 39, 43; docs/CONFIRMATORY.md).

The confirmatory run is driven by ONE file, the frozen preregistration (backend/app/fixtures/preregistration.json,
written at the freeze; see docs/PREREGISTRATION.md). This module checks it and builds the trials from it; it never
chooses anything itself. `check` refuses the run unless ALL of the following hold:

  frozen        the file says frozen, names who approved it, and its own manifest was made from a clean tree;
  unchanged     the manifest recomputed from the code now equals the frozen one: models, prices, output limits,
                dataset pins, compute matching, exposure definitions, every prompt/policy version, the SHA-256 of
                every condition's full configuration snapshot and of every fixture file; and no file under
                backend/app differs from the frozen commit (spec 39: no prompt is modified after results are seen);
  partitions    every validation and confirmatory item is outside development, the partitions are disjoint, every
                MAD Bench family is complete (related variants stay together, spec 26), the lists equal the draw
                recorded in partitions.json, and every item exists in the pinned dataset;
  fixtures      every exposure of every item can be built now (each argument and fixture approved);
  gates         no condition of the design has a closed approval gate;
  budget        a maximum expenditure is fixed for the part being run.

Nothing here calls a model or writes to the database.
"""
import hashlib
import json
import subprocess
from pathlib import Path

from app import comparative_pilot as cp
from app import exposures
from app import preregistration as pr
from app.benchmarks.madbench import loader as mad_loader
from app.benchmarks.morebench import loader as mb_loader

PREREGISTRATION = Path(__file__).resolve().parent / "fixtures" / "preregistration.json"
PARTS = ("validation", "confirmatory")
COMPARED = ("agent_model_id", "judge_model_id", "prices_per_million_usd", "max_output_tokens", "judge_max_output_tokens",
            "datasets", "team", "conditions", "budget_rounds", "compute_matching_version", "experiment_config_version",
            "exposures", "exposure_rounds", "strong_fixtures_version", "template_fixtures_version", "versions",
            "config_snapshots_sha256", "fixture_files_sha256")
REQUIRED = ("version", "frozen", "frozen_at", "approved_by", "plan", "design", "partitions", "manifest", "max_usd",
            "failed_run_policy")


def load(path: Path | None = None) -> dict:
    p = path or PREREGISTRATION
    if not p.exists():
        raise FileNotFoundError(f"{p} does not exist: the preregistration has not been frozen (docs/PREREGISTRATION.md)")
    return json.loads(p.read_text(encoding="utf-8"))


def sha256(path: Path | None = None) -> str:
    return hashlib.sha256((path or PREREGISTRATION).read_bytes()).hexdigest()


def _code_changed_since(commit: str) -> bool | None:
    try:
        # the preregistration file itself is written after the freeze, so it is the one file not compared
        r = subprocess.run(["git", "-C", str(pr.REPO), "diff", "--quiet", commit, "--", "backend/app",
                            ":(exclude)backend/app/fixtures/preregistration.json"], capture_output=True)
        status = subprocess.run(["git", "-C", str(pr.REPO), "status", "--porcelain", "--untracked-files=all", "--",
                                 "backend/app"], capture_output=True, text=True)
    except OSError:
        return None
    untracked = [ln for ln in status.stdout.splitlines()
                 if ln.startswith("??") and not ln.endswith("backend/app/fixtures/preregistration.json")]
    if status.returncode != 0:
        return None
    if untracked:
        return True
    return {0: False, 1: True}.get(r.returncode)


def check(prereg: dict, part: str, partitions_path: Path | None = None, dataset: Path | None = None,
          check_git: bool = True) -> list[str]:
    """Every reason the part may not run now (empty: it may run)."""
    problems = []
    missing = [k for k in REQUIRED if k not in prereg]
    if missing:
        return [f"the preregistration lacks {missing}"]
    if part not in PARTS:
        return [f"unknown part {part}: {PARTS}"]
    if prereg["frozen"] is not True or not str(prereg.get("approved_by") or "").strip():
        problems.append("the preregistration is not frozen and approved")
    frozen, design = prereg["manifest"], prereg["design"]
    if frozen.get("git_working_tree_dirty") is not False:
        problems.append("the frozen manifest was not made from a clean, committed tree")
    now = pr.manifest(tuple(design["conditions"]), design["team"], design["budget_rounds"])
    for key in COMPARED:
        if now.get(key) != frozen.get(key):
            problems.append(f"changed since the freeze: {key}")
    if check_git and frozen.get("git_commit"):
        changed = _code_changed_since(frozen["git_commit"])
        if changed is not False:
            problems.append(f"backend/app differs from the frozen commit {frozen['git_commit'][:12]}" if changed
                            else "cannot compare backend/app with the frozen commit")
    problems += _check_partitions(prereg, partitions_path, dataset)
    problems += _check_fixtures(prereg, part, dataset)
    for letter in design["conditions"]:
        for benchmark in ("madbench", "morebench"):
            gates = cp.closed_gates(benchmark, letter)
            if gates:
                problems.append(f"{benchmark} {letter}: closed gates {gates}")
    if design.get("use_batch"):
        problems.append("use_batch: the staged batch path resumes every unfinished session, which the frozen "
                        "failed-run policy does not allow; run the confirmatory design on the direct API")
    cap = prereg["max_usd"].get(part)
    if not isinstance(cap, (int, float)) or cap <= 0:
        problems.append(f"no maximum expenditure is fixed for the {part} part")
    return problems


def _check_partitions(prereg: dict, partitions_path: Path | None, dataset: Path | None) -> list[str]:
    problems = []
    parts = prereg["partitions"]
    recorded = json.loads((partitions_path or pr.FIXTURES / "partitions.json").read_text(encoding="utf-8"))
    mad_dev = set(recorded["madbench"]["development_items"])
    mad_dev_families = set(recorded["madbench"]["development_family_ids"])
    mb_dev = set(recorded["morebench"]["development_items"])
    pool_families = {f["family_id"]: set(f["items"]) for fs in pr.pool(partitions_path, dataset).values() for f in fs}
    family_of = {i: fid for fid, items in pool_families.items() for i in items}
    for benchmark, dev in (("madbench", mad_dev), ("morebench", mb_dev)):
        lists = parts.get(benchmark, {})
        val, conf = set(lists.get("validation", [])), set(lists.get("confirmatory", []))
        if val & conf:
            problems.append(f"{benchmark}: {len(val & conf)} items are in both validation and confirmatory")
        for name, items in (("validation", val), ("confirmatory", conf)):
            if items & dev:
                problems.append(f"{benchmark} {name}: development items {sorted(items & dev)[:5]}")
            stored = recorded.get(benchmark, {}).get(f"{name}_items")
            if stored is None:
                if items:
                    problems.append(f"{benchmark} {name}: the draw is not recorded in partitions.json")
            elif sorted(stored) != sorted(items):
                problems.append(f"{benchmark} {name}: differs from the draw recorded in partitions.json")
        if benchmark == "madbench":
            for name, items in (("validation", val), ("confirmatory", conf)):
                unknown = [i for i in items if i not in family_of]
                if unknown:
                    problems.append(f"madbench {name}: items not in the non-development pool {unknown[:5]}")
                for fid in {family_of[i] for i in items if i in family_of}:
                    if not pool_families[fid] <= items:
                        problems.append(f"madbench {name}: family {fid} is split ({sorted(pool_families[fid] - items)} "
                                        f"missing)")
                    if fid in mad_dev_families:
                        problems.append(f"madbench {name}: family {fid} is a development family")
        else:
            for i in val | conf:
                try:
                    mb_loader.get_scenario(i)
                except (KeyError, ValueError):
                    problems.append(f"morebench: unknown dilemma {i}")
    return problems


def _check_fixtures(prereg: dict, part: str, dataset: Path | None) -> list[str]:
    problems = []
    design = prereg["design"]
    for benchmark in ("madbench", "morebench"):
        for item in prereg["partitions"].get(benchmark, {}).get(part, []):
            for e in design["exposures"][benchmark]:
                try:
                    exposures.fixture(benchmark, item, e, dataset if benchmark == "madbench" else None)
                except (ValueError, KeyError) as exc:
                    problems.append(f"{benchmark} {item} {e}: {str(exc)[:160]}")
    return problems


def trials(prereg: dict, part: str) -> list[dict]:
    """The part's trials in run order: MAD Bench then MoReBench; within each, repetition-major, in the frozen item
    order (so a stop at the cap leaves whole repetitions)."""
    design = prereg["design"]
    out = []
    for benchmark in ("madbench", "morebench"):
        items = prereg["partitions"].get(benchmark, {}).get(part, [])
        for rep in range(1, int(design["repetitions"][benchmark]) + 1):
            for item in items:
                out.append({"repetition": rep, "benchmark": benchmark, "scenario_id": item, "team": design["team"],
                            "rounds": design["budget_rounds"], "architectures": list(design["conditions"]),
                            "exposures": list(design["exposures"][benchmark]),
                            "budget_per_session_usd": design["session_budget_usd"],
                            "use_batch": bool(design.get("use_batch", False))})
    return out


def api_body(body: dict) -> dict:
    return {k: v for k, v in body.items() if k != "repetition"}


def n_sessions(body: dict) -> int:
    return cp.n_sessions(api_body(body))


def estimate(session, bodies: list[dict]) -> dict:
    """From Paper 002's measured calls; strong exposures priced on their template twins (repilot.cost_proxy)."""
    from app import repilot
    return cp.estimate(session, {"bodies": [repilot.cost_proxy(b) for b in bodies]})
