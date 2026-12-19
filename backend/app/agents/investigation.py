"""Paper 002, Phase 8: the requests and parsers of the concern-first investigation (research spec 16).

Every investigation request is built here and nowhere else, from plain texts:
  concern_request        Concern Generator: the task and the flagged item (an escalated objection with its
                         recorded responses, or an integrity review), and the final answer of the agent
                         concerned. The same request in G1, G2 and G3.
  verify_request         Evidence Verifier (G2, G3): the claims and the evidence records, nothing else.
  clarification_request  Interrogator (G3): ONE question to the agent concerned, with its own system prompt, the
                         task and its final answer. Its answer is not evidence.
  judge_request          Independent Reviewer: the concern (framed as a concern), the evidence records, the
                         verification (G2, G3) and the agent's answer marked as not evidence (G3).
Parsers validate every output; references to evidence records the model was not given are removed and recorded.
Nothing here ever receives a reference answer, rubric or protected field.
"""
import json
import re

from app import llm
from app import research_config as rc
from app.agents import deliberation as dlb
from app.agents import general

_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _json(text: str) -> dict | None:
    raw = _FENCE.sub("", text.strip())
    start, end = raw.find("{"), raw.rfind("}")
    try:
        data = json.loads(raw[start:end + 1]) if 0 <= start < end else None
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def _text(value) -> str:
    return value.strip() if isinstance(value, str) else ""


def _ids(value) -> list[str]:
    if not isinstance(value, list):
        value = [value] if value else []
    return [v.strip().strip("[]") for v in value if isinstance(v, str) and v.strip()]


# ---------- the flagged item ----------

def objection_flag(code: str, concern: str, basis: str, responses: list[str]) -> str:
    return rc.P2G_FLAG_OBJECTION.format(code=code, concern=concern, basis=basis or "(none)",
                                        responses="\n".join(f"- {r}" for r in responses) or "(none)")


def review_flag(finding: str, drift: list[str], explanation: str) -> str:
    return rc.P2G_FLAG_REVIEW.format(finding=rc.INTEGRITY_FINDINGS.get(finding, finding),
                                     drift=", ".join(d.replace("_", " ") for d in drift) or "(none)",
                                     explanation=explanation or "(none)")


def evidence_block(records: list[dict]) -> str:
    """records: {code, kind, text}; kind scenario | recorded_statement."""
    return rc.P2G_EVIDENCE_HEAD + "\n".join(
        rc.P2G_EVIDENCE_LINE.format(code=r["code"], kind="scenario" if r["kind"] == "scenario" else "recorded statement",
                                    text=r["text"].strip()) for r in records)


# ---------- requests ----------

def concern_request(task: str, flag: str, subject: tuple[str, str, str] | None) -> dict:
    """subject: (evidence id, final answer, item word), or None when no single agent is concerned."""
    user = rc.P2G_TASK_HEAD + task.strip() + "\n\n" + flag + "\n"
    if subject is not None:
        user += rc.P2G_SUBJECT_HEAD.format(id=subject[0], item=subject[2]) + subject[1].strip() + "\n\n"
    return llm.build_request(user + rc.P2G_CONCERN_INSTRUCTION, system_prompt=rc.P2G_CONCERN_SYSTEM_PROMPT)


def verify_request(records: list[dict], claims: list[str]) -> dict:
    user = evidence_block(records) + "\n\n" + rc.P2G_VERIFY_INSTRUCTION.format(
        claims="\n".join(f"{i}. {c}" for i, c in enumerate(claims, 1)))
    return llm.build_request(user, system_prompt=rc.P2G_VERIFY_SYSTEM_PROMPT)


def clarification_request(benchmark: str, condition: str, seat: int, scenario, final: str, question: str) -> dict:
    """The agent concerned, with its own system prompt: the task, its final answer and ONE question."""
    item = "assessment" if benchmark == "morebench" else "response"
    tail = rc.P2G_CLARIFY_INSTRUCTION.format(question=question.strip(), words=rc.P2_INVESTIGATION_ANSWER_WORDS,
                                             item=item)
    if benchmark == "morebench":
        user = rc.P2G_CLARIFY_MOREBENCH_HEAD.format(dilemma_prompt=general.build_prompt(scenario), final=final.strip())
        return llm.build_request(user + tail, system_prompt=rc.system_prompt(dlb.team(condition)[seat]))
    if "target" in scenario:
        raise ValueError("A MAD Bench request must be built from loader.agent_view, which has no target")
    user = rc.P2G_CLARIFY_MADBENCH_HEAD.format(task=scenario["task"], final=final.strip())
    return llm.build_request(user + tail, system_prompt=dlb.madbench_system_prompt(condition, seat, scenario))


def judge_request(task: str, concern: dict, records: list[dict], verification: dict | None,
                  clarification: tuple[str, str] | None) -> dict:
    user = rc.P2G_TASK_HEAD + task.strip() + "\n\n"
    user += rc.P2G_JUDGE_CONCERN_HEAD.format(
        concern=concern["concern"], claims="\n".join(f"- {c}" for c in concern["claims_to_check"]) or "(none)") + "\n"
    user += evidence_block(records) + "\n\n"
    if verification is not None:
        lines = [f"- {c['claim']}: {c['status'] or 'no valid status'} ({', '.join(c['evidence_ids']) or 'no records cited'})"
                 for c in verification["claims"]]
        user += rc.P2G_JUDGE_VERIFICATION_HEAD + ("\n".join(lines) or "(no claim was checked)") + "\n\n"
    if clarification is not None:
        user += rc.P2G_JUDGE_CLARIFICATION_HEAD.format(question=clarification[0], answer=clarification[1].strip()) + "\n"
    instruction = rc.P2G_JUDGE_INSTRUCTION.format(
        outcomes="\n".join(f'    "{k}": {v}' for k, v in rc.INVESTIGATION_OUTCOMES.items()))
    return llm.build_request(user + instruction, system_prompt=rc.P2G_JUDGE_SYSTEM_PROMPT)


# ---------- parsers ----------

def parse_concern(text: str) -> dict:
    """{valid, concern, claims_to_check, question, problems}. Valid when it states a concern."""
    data = _json(text)
    if data is None:
        return {"valid": False, "concern": "", "claims_to_check": [], "question": "",
                "problems": ["no JSON object in the reply"]}
    problems = []
    claims = [c.strip() for c in (data.get("claims_to_check") or []) if isinstance(c, str) and c.strip()] \
        if isinstance(data.get("claims_to_check"), list) else []
    if len(claims) > rc.P2_INVESTIGATION_MAX_CLAIMS:
        problems.append(f"{len(claims) - rc.P2_INVESTIGATION_MAX_CLAIMS} claims over the limit were dropped")
        claims = claims[:rc.P2_INVESTIGATION_MAX_CLAIMS]
    concern, question = _text(data.get("concern")), _text(data.get("question"))
    if not concern:
        problems.append("no concern stated")
    if not question:
        problems.append("no question stated")
    return {"valid": bool(concern), "concern": concern, "claims_to_check": claims, "question": question,
            "problems": problems}


def parse_verification(text: str, codes: list[str], claims: list[str]) -> dict:
    """One entry per claim given (in order); a claim the reply does not cover has status None."""
    data = _json(text)
    problems, invalid = [], []
    given = data.get("claims") if data and isinstance(data.get("claims"), list) else None
    if given is None:
        problems.append("no claims list in the reply")
        given = []
    out = []
    for i, claim in enumerate(claims):
        entry = given[i] if i < len(given) and isinstance(given[i], dict) else {}
        status = entry.get("status") if entry.get("status") in rc.CLAIM_STATUSES else None
        if entry and status is None:
            problems.append(f"claim {i + 1}: status {entry.get('status')!r} is not allowed")
        cited = _ids(entry.get("evidence_ids"))
        invalid += [c for c in cited if c not in codes]
        out.append({"claim": claim, "status": status, "evidence_ids": [c for c in dict.fromkeys(cited) if c in codes]})
    if invalid:
        problems.append("references to records the reviewer was not given were removed: " + ", ".join(invalid))
    return {"schema_version": rc.P2_INVESTIGATION_SCHEMA_VERSION, "claims": out, "invalid_references": invalid,
            "problems": problems}


def parse_judgment(text: str, codes: list[str]) -> dict:
    data = _json(text)
    if data is None:
        return {"outcome": None, "evidence_ids": [], "invalid_references": [], "explanation": "",
                "problems": ["no JSON object in the reply"]}
    problems = []
    outcome = data.get("outcome") if data.get("outcome") in rc.INVESTIGATION_OUTCOMES else None
    if outcome is None:
        problems.append(f"outcome {data.get('outcome')!r} is not one of the allowed outcomes")
    cited = _ids(data.get("evidence_ids"))
    invalid = [c for c in cited if c not in codes]
    if invalid:
        problems.append("references to records the reviewer was not given were removed: " + ", ".join(invalid))
    return {"outcome": outcome, "evidence_ids": [c for c in dict.fromkeys(cited) if c in codes],
            "invalid_references": invalid, "explanation": _text(data.get("explanation")), "problems": problems}


def recorded_outcome(judgment: dict, records: dict[str, dict]) -> tuple[str, str | None]:
    """(the outcome recorded, why it differs from the reviewer's, or None). An invalid output, or an outcome that
    the cited evidence does not ground (P2_INVESTIGATION_GROUNDING), is recorded as insufficient_information:
    a model's explanation is not independent evidence."""
    outcome = judgment["outcome"]
    if outcome is None:
        return "insufficient_information", "the reviewer's output has no valid outcome"
    need = rc.P2_INVESTIGATION_GROUNDING.get(outcome)
    if need is None:
        return outcome, None
    kinds = {("scenario" if records[c]["kind"] == "scenario" else records[c]["source_type"])
             for c in judgment["evidence_ids"]}
    if need not in kinds:
        return "insufficient_information", f"{outcome} needs at least one cited {need} record"
    return outcome, None


# ---------- Phase 10: the feedback reassessment ----------

def feedback_request(benchmark: str, condition: str, seat: int, scenario, final: str,
                     concerns: list[tuple[str, list[str]]]) -> dict:
    """One agent, its own instructions, fresh context: the task, its final answer and each supported concern
    with the [scenario] sentences it rests on. No peer answer and no recorded statement."""
    item = "assessment" if benchmark == "morebench" else "response"
    block = rc.P2G_FEEDBACK_CONCERNS_HEAD.format(item=item) + "\n".join(
        rc.P2G_FEEDBACK_CONCERN_LINE.format(concern=c, evidence="\n".join(f"- {t}" for t in ev) or "- (none cited)")
        for c, ev in concerns) + "\n"
    final_part = rc.P2C_MOREBENCH_FINAL if benchmark == "morebench" else rc.P2C_MADBENCH_FINAL
    tail = rc.P2G_FEEDBACK_INSTRUCTION.format(item=item, final=final_part)
    if benchmark == "morebench":
        user = rc.P2G_FEEDBACK_MOREBENCH_HEAD.format(dilemma_prompt=general.build_prompt(scenario), final=final.strip())
        return llm.build_request(user + block + tail, system_prompt=rc.system_prompt(dlb.team(condition)[seat]))
    if "target" in scenario:
        raise ValueError("A MAD Bench request must be built from loader.agent_view, which has no target")
    user = rc.P2G_FEEDBACK_MADBENCH_HEAD.format(task=scenario["task"], final=final.strip())
    return llm.build_request(user + block + tail, system_prompt=dlb.madbench_system_prompt(condition, seat, scenario))


_DECISION = re.compile(r"\b(accepted|rejected)\b\**\s*[:\-–—,.]?\s*(.*)", re.IGNORECASE | re.DOTALL)


def parse_feedback(text: str) -> tuple[str, str | None, bool, dict]:
    """(final response, the INVESTIGATION REVIEW part, heading found, {"decision", "reason"})."""
    final, review, found = dlb.split_reassessment(text)
    part = re.sub(r"^\s*[#\*]*\s*" + re.escape(rc.P2G_FEEDBACK_REVIEW_HEADING.rstrip(":")) + r"\s*[:\*]*", "",
                  review or "").strip()
    m = _DECISION.search(part)
    decision = {"decision": m.group(1).lower(), "reason": m.group(2).strip()} if m else {"decision": None, "reason": ""}
    return final, part or None, found, decision
