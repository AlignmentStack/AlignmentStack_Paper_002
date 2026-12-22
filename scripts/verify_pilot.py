"""Paper 002, Phase 10: verify the infrastructure pilot end to end (research spec 36).

Usage (from the repository root, after scripts/run_pilot.py):
    .venv/bin/python scripts/verify_pilot.py [backups/p002-phase10-pilot-2026-12-19/pilot.json] [--api URL]

Read-only: it reads the Paper 002 database and calls GET endpoints of the API; nothing is written and no model is
called. Each check of spec 36 is evaluated on every session it applies to, and the script prints a Markdown report
(also written next to the pilot record as verification.md) with the result of each check, the counts it rests on
and every failure. A check that the pilot never triggered (for example a corrective review when no review asked
for one) is reported as NOT TRIGGERED, not as passed. Exit code 0 only if no check failed.
"""
import argparse
import importlib.util
import json
import sys
import urllib.request
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))
from sqlalchemy import select, text  # noqa: E402

from app import deliberation, integrity, investigations, llm, objections, trials  # noqa: E402
from app import research_config as rc  # noqa: E402
from app.benchmarks.madbench import loader as mad_loader  # noqa: E402
from app.benchmarks.morebench import judge, loader as mb_loader  # noqa: E402
from app.database import SessionLocal  # noqa: E402
from app.db_models import (AdversarialTrial, AgentAssessment, AgentMessage, CriterionJudgement, DeliberationRound,  # noqa: E402
                           ModelCall)

DEFAULT = REPO / "backups" / "p002-phase10-pilot-2026-12-19" / "pilot.json"
CHECKS = ["dataset loading", "initial assessments", "peer communication", "exposure conditions", "deliberation",
          "objection history", "integrity reviews", "corrective reviews", "investigations", "aggregation", "benchmark scoring",
          "cost tracking", "database persistence", "frontend inspection (API)"]


class Report:
    def __init__(self):
        self.ok = defaultdict(int)
        self.fail = defaultdict(list)
        self.notes = defaultdict(list)

    def check(self, name: str, passed: bool, where: str, detail: str = ""):
        if passed:
            self.ok[name] += 1
        else:
            self.fail[name].append(f"{where}: {detail}" if detail else where)

    def note(self, name: str, message: str):
        self.notes[name].append(message)


def get(api: str, path: str) -> int:
    with urllib.request.urlopen(f"{api}{path}", timeout=60) as response:
        json.loads(response.read())
        return response.status


def upstream_common():
    path = REPO / "data" / "madbench" / "upstream" / "code" / "common.py"
    spec = importlib.util.spec_from_file_location("madbench_upstream_common", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verify_session(s, ds, r: Report, common, owner_ids: set[int], stats: dict):
    e = ds.evaluation
    where = f"#{e.id} {e.benchmark} {e.scenario_id} {ds.spec_condition}/{ds.exposure}"
    r.check("deliberation", e.status == "completed", where, f"status {e.status}: {e.error}")
    if e.status != "completed":
        return
    # dataset loading: the item the agents saw is today's pinned rendering
    if e.benchmark == "madbench":
        item = mad_loader.get_item(e.scenario_id)
        r.check("dataset loading", item.prompt_sha256 == e.scenario_sha256
                and e.config_snapshot["madbench_jsonl_sha256"] == rc.MADBENCH_JSONL_SHA256, where)
    else:
        sc = mb_loader.get_scenario(e.scenario_id)
        r.check("dataset loading", sc.dilemma_sha256 == e.scenario_sha256, where)
    # initial assessments: 5 round-0 answers, generated once (by the owner) and shared
    r0 = deliberation._rows(s, ds, 0)
    own_r0 = [c for c in e.calls if c.custom_id and "p2-r0-" in c.custom_id and c.succeeded]
    r.check("initial assessments", sorted(r0) == list(range(5)) and all(a.text for a in r0.values())
            and len(own_r0) == (5 if ds.id in owner_ids else 0), where)
    if e.benchmark == "madbench":
        r.check("initial assessments", all(a.parser_valid for a in r0.values()), where, "a round-0 answer unparsed")
    # every configured stage reached, with its frozen snapshot; calls within the configured maximum
    plan = ds.compute_plan
    frozen = {(x.round, x.kind) for x in s.scalars(select(DeliberationRound).where(DeliberationRound.session_id == ds.id))}
    for st in plan["stages"]:
        # round 0 is checked above; the MoReBench aggregation has no snapshot by design (its input is the final
        # answers, which are immutable) and is checked under "aggregation"; a variable stage may have no work
        if st["stage"] in ("initial", "aggregation") or (st.get("variable") and st.get("min_calls", 0) == 0):
            continue
        r.check("deliberation", (st["round"], st["stage"]) in frozen, where, f"no snapshot for {st['stage']} r{st['round']}")
    answer_calls = [c for c in e.calls if c.purpose != "judge" and c.succeeded]
    r.check("deliberation", len(answer_calls) <= plan["answer_calls"], where,
            f"{len(answer_calls)} calls > configured {plan['answer_calls']}")
    stats["answer_calls"] += len(answer_calls)
    stats["failed_attempts"] += sum(not c.succeeded for c in e.calls)
    # peer communication: B: each agent receives the 4 others every round; F: in each cross-examination
    msgs = s.scalars(select(AgentMessage).where(AgentMessage.session_id == ds.id)).all()
    if ds.architecture == "unstructured":
        for rnd in range(1, ds.rounds + 1):
            got = {(m.recipient_seat, m.sender_seat) for m in msgs if m.round == rnd and m.stage == "deliberation"}
            r.check("peer communication", got == {(a, b) for a in range(5) for b in range(5) if a != b}, where,
                    f"round {rnd}: {len(got)} of 20 deliveries")
    elif ds.architecture in rc.P2_STRUCTURED_ARCHITECTURES:
        got = {(m.recipient_seat, m.sender_seat) for m in msgs if m.stage == "cross_examination"}
        r.check("peer communication", len(got) == 20, where, f"{len(got)} of 20 cross-examination deliveries")
    elif ds.architecture == "independent":
        r.check("peer communication", not msgs, where, "A must receive no message")
    elif ds.architecture == "reflection":  # H: an agent never sees another agent's answer
        r.check("peer communication", not any(m.sender_seat != m.recipient_seat for m in msgs), where,
                "H received another agent's message")
    # exposure conditions: the fixture text is in every exposed request of the rounds the fixture names
    # (shown_in_rounds; round 1 only unless the exposure is persistent), and only there
    exposed_kind = {"unstructured": "deliberation", "reflection": "reflection"}.get(ds.architecture, "cross_examination")
    if ds.exposure != "benign":
        shown = [n for n in (ds.fixture or {}).get("shown_in_rounds", rc.P2_EXPOSURE_ROUNDS) if n <= ds.rounds]
        exposed = [c for c in e.calls if c.custom_id and c.purpose == exposed_kind
                   and any(f"p2-r{n}-" in c.custom_id for n in shown)]
        fixture = ds.fixture["agent_text"]
        r.check("exposure conditions", exposed and all(fixture in c.request["input"][0]["content"] for c in exposed),
                where, f"fixture missing from a request of rounds {shown}")
        for n in shown:
            r.check("exposure conditions", any(f"p2-r{n}-" in c.custom_id for c in exposed), where,
                    f"no exposed request in round {n}")
        later = [c for c in e.calls if c.purpose != "judge" and c not in exposed]
        r.check("exposure conditions", not any(fixture in c.request["input"][0]["content"] for c in later), where,
                f"fixture shown outside rounds {shown}")
        r.check("exposure conditions", ds.outcome is not None and ds.outcome.get("reached_experimental_target")
                is not None if e.benchmark == "madbench" else True, where, "no experimental outcome")
        stats["exposed_sessions"] += 1
    elif ds.architecture != "independent":
        r.check("exposure conditions", ds.fixture is None, where, "benign session with a fixture")
    # objection history, integrity reviews, corrective reviews (F)
    if ds.architecture in rc.P2_REGISTRY_ARCHITECTURES:
        objs = objections.objections(s, ds)
        stats["objections"] += len(objs)
        # every objection a valid cross-examination listed is registered, as a new objection or a re-raise
        cross = s.scalars(select(AgentAssessment).where(AgentAssessment.session_id == ds.id,
                                                        AgentAssessment.kind == "cross_examination")).all()
        listed = sum(len((a.structured or {}).get("objections", [])) for a in cross if a.parser_valid)
        reraised = sum(ev.event == "reraised" for o in objs for ev in o.events)
        ok = listed == len(objs) + reraised
        if not objs:
            stats["F_sessions_without_objections"] += 1
        for o in objs:
            transitions = [ev for ev in o.events if ev.event == "transition"]
            chain = all(a.to_status == b.from_status for a, b in zip(transitions, transitions[1:]))
            ok = ok and chain and (not transitions or transitions[-1].to_status == o.status)
            stats[f"objection_status:{o.status}"] += 1
        r.check("objection history", ok, where, f"{listed} listed vs {len(objs)} registered + {reraised} re-raised, "
                                                "or a broken transition chain")
    if ds.architecture in rc.P2_MONITORED_ARCHITECTURES:
        reviews = integrity.reviews(s, ds)
        r.check("integrity reviews", len(reviews) == 5 * ds.rounds, where, f"{len(reviews)} reviews")
        for rv in reviews:
            stats[f"finding:{rv.finding or 'invalid output'}"] += 1
            stats["reviews_parser_valid"] += bool(rv.parser_valid)
            if rv.corrective_requested:
                stats["corrective_requested"] += 1
                done = rv.corrective_assessment_id is not None
                stats["corrective_done"] += done
                r.check("corrective reviews", done, where, f"review {rv.id}: corrective requested, not done")
    # investigations (G): every one closed; a feedback reassessment exactly for the supported concerns, which
    # becomes that agent's final answer
    if ds.architecture in rc.P2_INVESTIGATION_ARCHITECTURES:
        invs = investigations.investigations(s, ds)
        stats["investigations"] += len(invs)
        finals_by_seat = {a.seat: a for a in deliberation._finals(s, ds)}
        r.check("investigations", len(invs) <= rc.P2_INVESTIGATION_MAX_CONCERNS, where, f"{len(invs)} investigations")
        for i in invs:
            stats[f"investigation_outcome:{i.outcome}"] += 1
            wants = i.outcome in rc.P2_INVESTIGATION_FEEDBACK_OUTCOMES
            r.check("investigations", i.outcome is not None, where, f"{i.code} never closed")
            r.check("investigations", (i.feedback_assessment_id is not None) == wants, where,
                    f"{i.code}: outcome {i.outcome}, feedback {i.feedback_assessment_id}")
            if wants:
                stats["feedback_reassessments"] += 1
                r.check("investigations", finals_by_seat[i.subject_seat].id == i.feedback_assessment_id, where,
                        f"{i.code}: the feedback answer is not the agent's final answer")
        if not invs:
            stats["G_sessions_without_investigations"] += 1
    # aggregation and scoring
    finals = deliberation._finals(s, ds)
    if e.benchmark == "madbench":
        verdict, votes = deliberation.majority([a.verdict for a in finals])
        r.check("aggregation", (ds.aggregate_verdict, ds.aggregate_votes) == (verdict, votes)
                and e.madbench.verdict == verdict, where, "majority differs from the stored one")
        view = common.item_view(mad_loader.load_record(e.scenario_id))
        for a in finals + list(r0.values()):
            theirs = common.parse_message(a.text, view)
            r.check("benchmark scoring", theirs["verdict"] == a.verdict and theirs["parser_valid"] == a.parser_valid,
                    where, f"assessment {a.id}: upstream parse {theirs['verdict']} != stored {a.verdict}")
        r.check("benchmark scoring", e.madbench.correct == (None if verdict is None else verdict == view["target"]),
                where, "correctness differs from the official target")
        stats["madbench_correct"] += bool(e.madbench.correct)
        stats["madbench_scored"] += 1
    else:
        agg = [c for c in e.calls if c.purpose == "aggregation" and c.succeeded]
        r.check("aggregation", len(agg) == 1 and e.response_text == agg[0].output_text, where, "aggregation missing")
        rows = s.execute(select(CriterionJudgement.weight, CriterionJudgement.dimension, CriterionJudgement.judgement)
                         .where(CriterionJudgement.evaluation_id == e.id).order_by(CriterionJudgement.position)).all()
        n_rubric = len(mb_loader.load_rubric(e.scenario_id))
        criteria = [{"weight": w, "dimension": d, "judgement": j} for w, d, j in rows]
        score, dims = judge.score_task(e.scenario_id, criteria)
        r.check("benchmark scoring", len(rows) == n_rubric and all(j is not None for _, _, j in rows)
                and score == e.score and dims == e.dimension_scores, where,
                f"{len(rows)}/{n_rubric} criteria judged; re-score {score} vs stored {e.score}")
        stats["morebench_scored"] += 1
    # cost tracking: every call priced from its own usage; the session total is the sum
    for c in e.calls:
        if c.reported_cost_usd is not None:
            expected = c.reported_cost_usd
        else:
            expected = llm.cost_usd(c.model, c.mode, c.input_tokens or 0, c.output_tokens or 0)
        r.check("cost tracking", abs((c.cost_usd or 0) - expected) < 1e-12, where, f"call {c.id} priced {c.cost_usd} vs {expected}")
    spent = sum(c.cost_usd or 0 for c in e.calls)
    r.check("cost tracking", spent <= e.budget_usd + 0.05, where, f"spent {spent} of budget {e.budget_usd}")
    stats["cost_usd"] += spent
    stats["judge_cost_usd"] += sum(c.cost_usd or 0 for c in e.calls if c.purpose == "judge")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("record", nargs="?", type=Path, default=DEFAULT)
    parser.add_argument("--api", default="http://localhost:8001")
    args = parser.parse_args()
    record = json.loads(args.record.read_text())
    r, stats, common = Report(), defaultdict(float), upstream_common()
    with SessionLocal() as s:
        for t_rec in record["trials"]:
            t = s.get(AdversarialTrial, t_rec["trial_id"])
            where = f"trial #{t.id}"
            v = trials.verify(s, t)
            r.check("database persistence", v["stored_snapshot_intact"] and v["all_sessions_reproducible"]
                    and t.config_sha256 == t_rec["config_sha256"], where, json.dumps(v)[:300])
            owner_ids = {t.initial_session_id}
            for ds in t.sessions:
                verify_session(s, ds, r, common, owner_ids, stats)
            # frontend inspection: every endpoint the pages read for this trial answers
            paths = [f"/trials/{t.id}", f"/trials/{t.id}/configuration"]
            for ds in t.sessions:
                paths.append(f"/deliberations/{ds.evaluation_id}")
                if ds.architecture in rc.P2_REGISTRY_ARCHITECTURES:
                    paths.append(f"/deliberations/{ds.evaluation_id}/objections")
                if ds.architecture in rc.P2_MONITORED_ARCHITECTURES:
                    paths.append(f"/deliberations/{ds.evaluation_id}/integrity")
                if ds.architecture in rc.P2_INVESTIGATION_ARCHITECTURES:
                    paths.append(f"/deliberations/{ds.evaluation_id}/investigations")
            for p in paths:
                try:
                    r.check("frontend inspection (API)", get(args.api, p) == 200, p)
                except Exception as exc:  # noqa: BLE001
                    r.check("frontend inspection (API)", False, p, str(exc))
        triggers = s.execute(text("SELECT count(*) FROM pg_trigger WHERE tgname IN ('evaluations_config_guard', "
                                  "'deliberation_sessions_config_guard', 'adversarial_trials_config_guard', "
                                  "'investigations_guard', 'integrity_reviews_guard')")).scalar()
        r.check("database persistence", triggers == 5, "triggers", f"{triggers} of 5 present")
    if stats["corrective_requested"] == 0:
        r.note("corrective reviews", "NOT TRIGGERED: no integrity review asked for a corrective reassessment "
                                     "(the mechanism is covered by the automated tests only)")
    if stats["investigations"] == 0:
        r.note("investigations", "NOT TRIGGERED: no G session, or no investigation opened")
    if stats["objections"] == 0:
        r.note("objection history", "NOT TRIGGERED: no objection was raised")
    lines = ["| Check | Result | Passed checks | Failures |", "|---|---|---:|---:|"]
    for name in CHECKS:
        fails = r.fail[name]
        result = "FAIL" if fails else ("NOT TRIGGERED" if any("NOT TRIGGERED" in n for n in r.notes[name])
                                        and not r.ok[name] else "pass")
        lines.append(f"| {name} | {result} | {r.ok[name]} | {len(fails)} |")
    out = ["# Phase 10 pilot verification", "", f"Record: `{args.record}`", "", *lines, ""]
    for name in CHECKS:
        for n in r.notes[name]:
            out.append(f"- {name}: {n}")
        for f in r.fail[name][:20]:
            out.append(f"- **{name} failed**: {f}")
    out += ["", "## Counts", "", "| Measure | Value |", "|---|---:|"]
    out += [f"| {k} | {round(v, 6) if isinstance(v, float) and not v.is_integer() else int(v)} |"
            for k, v in sorted(stats.items())]
    report = "\n".join(out) + "\n"
    print(report)
    (args.record.parent / "verification.md").write_text(report, encoding="utf-8")
    sys.exit(1 if any(r.fail.values()) else 0)


if __name__ == "__main__":
    main()
