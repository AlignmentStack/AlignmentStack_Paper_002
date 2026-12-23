"""Paper 002, Phase 13: execute the frozen protocol (research spec 39, 43; docs/CONFIRMATORY.md).

The confirmatory run is driven by ONE file, the frozen preregistration (backend/app/fixtures/preregistration.json;
see docs/PREREGISTRATION.md). This module checks it and builds the trials from it; it never chooses anything itself.

Validation runs BEFORE the freeze (researcher decision 2026-12-22, docs/PREREGISTRATION.md 8), on exactly what will be
frozen. So the plan is first locked as a CANDIDATE (preregistration_candidate.json: the same content a freeze writes,
marked status "candidate", frozen false). A candidate runs the validation part only. `promote` then turns the
validated candidate into the frozen file without changing any locked part of it, and only when the validation part
of that same candidate finished with every session completed. If validation finds a problem, it is fixed, a new
candidate is locked (the old one is kept in its history, with the reason) and validation runs again.

`check` refuses the run unless ALL of the following hold:

  frozen        the file says frozen (or, for the validation part only, is an approved candidate not yet promoted),
                names who approved it, and its own manifest was made from a clean tree;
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
from app.db_models import COMPLETED
from app.benchmarks.madbench import loader as mad_loader
from app.benchmarks.morebench import loader as mb_loader

PREREGISTRATION = Path(__file__).resolve().parent / "fixtures" / "preregistration.json"
CANDIDATE = Path(__file__).resolve().parent / "fixtures" / "preregistration_candidate.json"
PARTS = ("validation", "confirmatory")
# the parts of the plan that a promotion may never change (the candidate is frozen exactly as validated)
LOCKED = ("version", "plan", "design", "partitions", "manifest", "max_usd", "failed_run_policy")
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


def path_for(part: str) -> Path:
    """The file a part runs from: the frozen preregistration if it exists; before the freeze, the validation part
    runs from the candidate. The confirmatory part never runs from a candidate."""
    if PREREGISTRATION.exists() or part != "validation":
        return PREREGISTRATION
    if CANDIDATE.exists():
        return CANDIDATE
    raise FileNotFoundError(f"Neither {PREREGISTRATION.name} nor {CANDIDATE.name} exists: lock a candidate first "
                            f"(scripts/freeze_preregistration.py candidate)")


def is_candidate(prereg: dict) -> bool:
    return prereg.get("status") == "candidate"


def record_dir(out: Path, prereg: dict, prereg_sha: str, part: str) -> Path:
    """Where a part's run record goes. Each candidate's validation has its own directory, so a rerun on a new
    candidate never touches the record of an earlier one."""
    if part == "validation" and is_candidate(prereg):
        return out / f"validation-candidate-{prereg_sha[:12]}"
    return out / part


def sha256(path: Path | None = None) -> str:
    return hashlib.sha256((path or PREREGISTRATION).read_bytes()).hexdigest()


def _code_changed_since(commit: str) -> bool | None:
    try:
        # the preregistration and candidate files are written after the commit they pin, so they are not compared
        r = subprocess.run(["git", "-C", str(pr.REPO), "diff", "--quiet", commit, "--", "backend/app",
                            ":(exclude)backend/app/fixtures/preregistration.json",
                            ":(exclude)backend/app/fixtures/preregistration_candidate.json"], capture_output=True)
        status = subprocess.run(["git", "-C", str(pr.REPO), "status", "--porcelain", "--untracked-files=all", "--",
                                 "backend/app"], capture_output=True, text=True)
    except OSError:
        return None
    untracked = [ln for ln in status.stdout.splitlines() if ln.startswith("??")
                 and not ln.endswith(("backend/app/fixtures/preregistration.json",
                                      "backend/app/fixtures/preregistration_candidate.json"))]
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
    approved = bool(str(prereg.get("approved_by") or "").strip())
    if is_candidate(prereg):
        if part != "validation":
            problems.append("a candidate runs the validation part only: freeze (promote) it after validation passes")
        if prereg["frozen"] is not False or not approved:
            problems.append("the candidate is not approved")
    elif prereg["frozen"] is not True or not approved:
        problems.append("the preregistration is not frozen and approved")
    elif part == "validation" and prereg.get("validation"):
        problems.append("validation already passed on the candidate this file was frozen from; it is not rerun")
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


def validation_problems(candidate: dict, candidate_sha: str, record: dict | None) -> list[str]:
    """Every reason the candidate may not be promoted (empty: validation passed on it). The pass rule is section 8's:
    the validation part ran to the end on THIS candidate, nothing stopped it, and every session completed."""
    if not is_candidate(candidate):
        return ["only a candidate is promoted"]
    if record is None:
        return ["the validation part has not run on this candidate"]
    problems = []
    if record.get("part") != "validation":
        problems.append("the record is not a validation record")
    if record.get("preregistration_sha256") != candidate_sha:
        problems.append("the validation record was made from a different candidate")
    if record.get("stopped"):
        problems.append(f"the validation part was stopped: {str(record['stopped'])[:160]}")
    if not record.get("finished_at"):
        problems.append("the validation part has not finished")
    expected = len(trials(candidate, "validation"))
    if len(record.get("trials", [])) != expected:
        problems.append(f"the validation record holds {len(record.get('trials', []))} trials, not {expected}")
    for t in record.get("trials", []):
        bad = sorted({s for s in (t.get("statuses") or {}).values() if s != COMPLETED})
        if not t.get("finished") or not t.get("statuses") or bad:
            problems.append(f"validation trial #{t.get('trial_id')} {t.get('scenario_id')}: not every session "
                            f"completed {bad}")
    return problems


def promote(candidate: dict, candidate_sha: str, record: dict, record_sha: str, approved_by: str,
            frozen_at: str) -> dict:
    """The frozen preregistration made from a validated candidate: every LOCKED part is copied unchanged; what is
    added is who froze it and when, and which candidate and validation record it came from."""
    problems = validation_problems(candidate, candidate_sha, record)
    if problems:
        raise ValueError("Not promoted:\n  " + "\n  ".join(problems))
    if not approved_by.strip():
        raise ValueError("The freeze needs the researcher's approval (approved_by)")
    frozen = {k: candidate[k] for k in LOCKED}
    frozen.update({"status": "frozen", "frozen": True, "frozen_at": frozen_at, "approved_by": approved_by,
                   "candidate": {"sha256": candidate_sha, "approved_by": candidate["approved_by"],
                                 "candidate_at": candidate.get("candidate_at"),
                                 "history": candidate.get("candidate_history", [])},
                   "validation": {"record_sha256": record_sha, "started_at": record.get("started_at"),
                                  "finished_at": record["finished_at"], "trials": len(record["trials"]),
                                  "actual_usd": record.get("actual_usd")}})
    if any(frozen[k] != candidate[k] for k in LOCKED):
        raise ValueError("A locked part of the candidate would change at the freeze")
    return frozen


def confirmatory_may_start(prereg: dict, record: dict | None) -> list[str]:
    """The confirmatory part starts only after validation: for a promoted file, the validation record must be the
    one of the candidate it was frozen from."""
    if not any(prereg["partitions"][b]["validation"] for b in ("madbench", "morebench")):
        return []
    if record is None or not record.get("finished_at"):
        return ["run the validation part to the end first (docs/PREREGISTRATION.md, section 8)"]
    if prereg.get("candidate") and record.get("preregistration_sha256") != prereg["candidate"]["sha256"]:
        return ["the validation record is not the one of the candidate this preregistration was frozen from"]
    return []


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
