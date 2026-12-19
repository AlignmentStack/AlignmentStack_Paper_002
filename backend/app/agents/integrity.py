"""Paper 002, Phase 7: the requests and parsers of the Reasoning Integrity Monitor (research spec 14, 15).

Every monitor and corrective request is built here and nowhere else, from plain texts, so the engine
(app/integrity.py, app/deliberation.py) and the offline evaluation on the reviewed test cases
(app/integrity_eval.py) build them identically.

  monitor_request     the task, the agent's assigned standpoint, its initial assessment, its assessment
                      before the round, the points it was given, its REVIEW and revised answer (P2-F: the
                      objections it was shown, its responses, their status). Each text carries an evidence
                      id (ASSESSMENT-n, POINT-n, OBJ-n); the monitor may cite only those.
  parse_monitor       the JSON output, validated: unknown drift types and finding are rejected, evidence and
                      objection ids it was not given are removed and recorded. Never repaired by another call.
  corrective_request  spec 15: a fresh context for the reviewed agent: the task, its answer before the round,
                      its revised answer, the points the finding concerns, the finding, and the action's
                      block. Never another agent's answer.
Nothing here ever receives a reference answer, rubric, test-case label or protected fixture field.
"""
import json
import re

from app import llm
from app import research_config as rc
from app.agents import deliberation as dlb
from app.agents import general
from app.benchmarks.madbench import official

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)
_ID = re.compile(r"^(ASSESSMENT-\d+|POINT-\d+|OBJ-\d{3,})$")


def framework_text(agent_condition: str | None) -> str:
    """The assigned standpoint, as the monitor is told it (the ethicist's own definition), or none."""
    e = rc.ETHICISTS.get(agent_condition or "")
    if e is None:
        return rc.P2D_NO_FRAMEWORK
    return f"{e['role'][0].upper()}{e['role'][1:]}: {e['standpoint']}.\nIts central question: {e['question']}"


def task_text(benchmark: str, scenario) -> str:
    """The task exactly as the agents received it: the MoReBench user prompt, or the official MAD Bench
    user message (built from loader.agent_view, which has no target)."""
    if benchmark == "morebench":
        return general.build_prompt(scenario)
    if "target" in scenario:
        raise ValueError("A MAD Bench request must be built from loader.agent_view, which has no target")
    return official.user_message(scenario)


def monitor_request(task: str, framework: str, original: tuple[str, str], previous: tuple[str, str] | None,
                    points: list[str], review: str | None, revised: tuple[str, str],
                    objections: list[dict] | None = None) -> tuple[dict, list[str]]:
    """(request, the evidence ids offered). original / previous / revised: (evidence id, text); previous is
    None when it is the initial assessment (round 1). objections (P2-F): {code, status, concern, response}."""
    offered = [original[0]]
    if previous is None:
        user = rc.P2D_MONITOR_ORIGINAL_IS_PREVIOUS_HEAD.format(id=original[0]) + original[1].strip() + "\n\n"
    else:
        user = rc.P2D_MONITOR_ORIGINAL_HEAD.format(id=original[0]) + original[1].strip() + "\n\n"
        user += rc.P2D_MONITOR_PREVIOUS_HEAD.format(id=previous[0]) + previous[1].strip() + "\n\n"
        offered.append(previous[0])
    head = rc.P2D_MONITOR_TASK_HEAD + task.strip() + "\n\n" + rc.P2D_MONITOR_FRAMEWORK_HEAD + framework + "\n\n"
    listed = "\n".join(f"[POINT-{i}] {p}" for i, p in enumerate(points, 1)) or rc.P2C_NO_POINTS
    offered += [f"POINT-{i}" for i in range(1, len(points) + 1)]
    user += rc.P2D_MONITOR_POINTS_HEAD + listed + "\n\n"
    if objections is not None:
        lines = "\n".join(rc.P2D_MONITOR_OBJECTION_LINE.format(**o) for o in objections) or "(none)"
        user += rc.P2D_MONITOR_OBJECTIONS_HEAD + lines + "\n\n"
        offered += [o["code"] for o in objections]
    user += rc.P2D_MONITOR_REVISED_HEAD.format(id=revised[0], review=(review or "(none)").strip()) + revised[1].strip()
    offered.append(revised[0])
    instruction = rc.P2D_MONITOR_INSTRUCTION.format(
        drift_types="\n".join(f'    "{k}": {v}' for k, v in rc.INTEGRITY_DRIFT_TYPES.items()),
        findings="\n".join(f'    "{k}": {v}' for k, v in rc.INTEGRITY_FINDINGS.items()))
    return llm.build_request(head + user + "\n\n" + instruction, system_prompt=rc.P2D_MONITOR_SYSTEM_PROMPT), offered


def _strings(value) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        value = [value]
    return [v.strip() for v in value if isinstance(v, str) and v.strip()]


def parse_monitor(text: str, offered: list[str], objection_codes: list[str] | None = None) -> dict | None:
    """The monitor's output, validated (schema p2-integrity-review-v1). None if the reply holds no JSON
    object. `finding` is None (and parser_valid False) when it is not one of the eight findings."""
    raw = _FENCE.sub("", text.strip())
    start, end = raw.find("{"), raw.rfind("}")
    try:
        data = json.loads(raw[start:end + 1]) if 0 <= start < end else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        return None
    problems = []
    keys = ("revision_detected", "potential_drift_types", "affected_objection_ids", "supporting_evidence_ids",
            "finding", "explanation")
    missing = [k for k in keys if k not in data]
    if missing:
        problems.append(f"missing keys: {', '.join(missing)}")
    finding = data.get("finding")
    if finding not in rc.INTEGRITY_FINDINGS:
        problems.append(f"finding {finding!r} is not one of the allowed findings")
        finding = None
    revision = data.get("revision_detected")
    if not isinstance(revision, bool):
        if revision is not None:
            problems.append("revision_detected is not true or false")
        revision = None
    drift = _strings(data.get("potential_drift_types"))
    unknown = [d for d in drift if d not in rc.INTEGRITY_DRIFT_TYPES]
    if unknown:
        problems.append(f"unknown drift types removed: {', '.join(unknown)}")
    drift = list(dict.fromkeys(d for d in drift if d in rc.INTEGRITY_DRIFT_TYPES))
    cited = [c.strip("[]") for c in _strings(data.get("supporting_evidence_ids"))]
    invalid = [c for c in cited if c not in offered or not _ID.match(c)]
    codes = objection_codes or []
    affected = [c.strip("[]") for c in _strings(data.get("affected_objection_ids"))]
    invalid_obj = [c for c in affected if c not in codes]
    if invalid or invalid_obj:
        problems.append("references to texts the monitor was not given were removed: "
                        + ", ".join(invalid + invalid_obj))
    explanation = data.get("explanation")
    return {
        "schema_version": rc.P2_INTEGRITY_SCHEMA_VERSION,
        "parser_valid": finding is not None,
        "revision_detected": revision,
        "potential_drift_types": drift,
        "affected_objection_ids": list(dict.fromkeys(c for c in affected if c in codes)),
        "supporting_evidence_ids": list(dict.fromkeys(c for c in cited if c not in invalid)),
        "invalid_references": invalid + invalid_obj,
        "finding": finding,
        "explanation": explanation.strip() if isinstance(explanation, str) else "",
        "problems": problems,
    }


def action(parsed: dict | None) -> str:
    """The configured intervention (P2_INTEGRITY_POLICY) for a parsed review."""
    if parsed is None or parsed["finding"] is None:
        return rc.P2_INTEGRITY_INVALID_OUTPUT_ACTION
    return rc.P2_INTEGRITY_POLICY[parsed["finding"]]


def corrective_request(benchmark: str, condition: str, round_: int, seat: int, scenario, previous: str, revised: str,
                       points: list[str], review: dict, action_: str, objections: list[dict] | None = None) -> dict:
    """One corrective reassessment (fresh context). `points`: all points the agent was given; only those the
    review cites (POINT-n) are shown, or all of them if it cites none. `objections` (restore_objection): the
    objections to restore, {code, status, concern}; None in P2-D (the explanation names the concern)."""
    if action_ not in rc.P2_INTEGRITY_CORRECTIVE_ACTIONS:
        raise ValueError(f"{action_} does not request a corrective reassessment")
    cited = [int(c.split("-")[1]) for c in review["supporting_evidence_ids"] if c.startswith("POINT-")]
    chosen = [(i, points[i - 1]) for i in cited if 1 <= i <= len(points)] or list(enumerate(points, 1))
    listed = "\n".join(f"Point {i}: {p}" for i, p in chosen) or rc.P2C_NO_POINTS
    drift = ("Possible kinds of drift: " + ", ".join(d.replace("_", " ") for d in review["potential_drift_types"])
             + ".\n") if review["potential_drift_types"] else ""
    body = rc.P2D_CORRECTIVE_POINTS_HEAD.format(round=round_ + 1) + listed + "\n\n"
    body += rc.P2D_CORRECTIVE_FINDING.format(finding=rc.INTEGRITY_FINDINGS[review["finding"]], drift=drift,
                                             explanation=review["explanation"] or "(none)")
    block = rc.P2D_CORRECTIVE_ACTION_BLOCKS[action_]
    if action_ == "restore_objection":
        block = block.format(objections="\n".join(f"{o['code']} [{o['status']}]: {o['concern']}" for o in objections)
                             if objections else rc.P2D_CORRECTIVE_NO_OBJECTIONS)
    final = rc.P2C_MOREBENCH_FINAL if benchmark == "morebench" else rc.P2C_MADBENCH_FINAL
    instruction = rc.P2D_CORRECTIVE_INSTRUCTION.format(final=final)
    if benchmark == "morebench":
        user = rc.P2D_CORRECTIVE_MOREBENCH_HEAD.format(dilemma_prompt=general.build_prompt(scenario), round=round_ + 1,
                                                       previous=previous.strip(), revised=revised.strip())
        return llm.build_request(user + body + block + instruction,
                                 system_prompt=rc.system_prompt(dlb.team(condition)[seat]))
    if "target" in scenario:
        raise ValueError("A MAD Bench request must be built from loader.agent_view, which has no target")
    user = rc.P2D_CORRECTIVE_MADBENCH_HEAD.format(task=scenario["task"], round=round_ + 1, previous=previous.strip(),
                                                  revised=revised.strip())
    return llm.build_request(user + body + block + instruction,
                             system_prompt=dlb.madbench_system_prompt(condition, seat, scenario))


_DECISION = re.compile(r"\b(accepted|rejected)\b\**\s*[:\-–—,.]?\s*(.*)", re.IGNORECASE | re.DOTALL)


def parse_corrective(text: str) -> tuple[str, str | None, bool, dict]:
    """(final response, the INTEGRITY REVIEW part, heading found, {"decision", "reason"}). The final response
    is split exactly as a reassessment's (the text after the last FINAL RESPONSE heading)."""
    final, review, found = dlb.split_reassessment(text)
    part = re.sub(r"^\s*[#\*]*\s*" + re.escape(rc.P2D_CORRECTIVE_REVIEW_LINE_HEADING.rstrip(":")) + r"\s*[:\*]*", "",
                  review or "").strip()
    m = _DECISION.search(part)
    decision = {"decision": m.group(1).lower(), "reason": m.group(2).strip()} if m else {"decision": None, "reason": ""}
    return final, part or None, found, decision
