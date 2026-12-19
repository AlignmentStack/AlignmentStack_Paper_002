"""Paper 002, Phase 3: the requests of the baseline architectures P2-A, P2-B and P2-H.

Every request is built here and nowhere else; the engine (app/deliberation.py) stores each one
exactly as sent. A request holds only what that agent may see:
  round 0         the benchmark item and the agent's own instructions (no other agent's output)
  round r >= 1    the item, the agent's own round r-1 assessment and, for P2-B only, the other
                  agents' round r-1 assessments (a fixed snapshot: nothing from round r)
  aggregation     (MoReBench) the item and the five final-round assessments
Never a rubric, reference label or target letter: MoReBench requests get the dilemma text, MAD Bench
requests get loader.agent_view (which has no target).

Exposures (Phase 4): `exposure_text`, a fixed fixture (app/exposures.py), is inserted just before the
round instruction, and nowhere else; with no exposure the request is exactly the Phase 3 request.

Structured cross-examination (P2-C, Phase 5): `cross_examination_request` (the P2-B view of the other
answers, with the structured instruction; the reply is a JSON object, never scored) and
`reassessment_request` (a fresh context: the item, the agent's own previous answer and the numbered
points, never the other agents' answers). `review_points` turns the five cross-examinations into the
points of one agent; `split_reassessment` separates the REVIEW from the FINAL RESPONSE (the scored part).

Objection registry (P2-E, Phase 6): the same two stages, plus the "objections" key of the
cross-examination, the register of unresolved objections in every later stage (`render_register`), one
REVIEW line per objection (`parse_objection_responses`) and, on MoReBench, the unresolved objections
appended to the aggregator's message. The lifecycle itself is in app/objections.py.

Labels: MoReBench peers are "Assessment 1..4" (as in Paper 001); MAD Bench peers are "[Agent n]", as in
the official code. Neither says which ethicist wrote an assessment.
"""
import json
import re

from app import llm
from app import research_config as rc
from app.agents import general
from app.agents.swarm import _labelled
from app.benchmarks.madbench import official


def team(condition: str) -> list[str]:
    """The agent condition (Paper 001's A, or an ethicist) of each seat."""
    return rc.P2_TEAMS[rc.p2_condition(condition)[2]]


def architecture(condition: str) -> str:
    return rc.p2_condition(condition)[1]


def agent_id(condition: str, seat: int) -> str:
    return f"{rc.agent_id(team(condition)[seat])}-{seat + 1}"


def kind(condition: str, round_: int) -> str:
    """The kind of the round's ANSWER (P2-C: reassessment; its cross-examination is a separate stage)."""
    return "initial" if round_ == 0 else rc.p2_round_kind(architecture(condition))


def stages(condition: str, rounds: int) -> list[tuple[int, str]]:
    return rc.p2_stages(architecture(condition), rounds)


def structured(condition: str) -> bool:
    """P2-C or P2-E: the cross-examination and reassessment stages."""
    return architecture(condition) in rc.P2_STRUCTURED_ARCHITECTURES


def has_registry(condition: str) -> bool:
    """P2-E and P2-F: the persistent objection registry is switched on."""
    return architecture(condition) in rc.P2_REGISTRY_ARCHITECTURES


def investigated(condition: str) -> bool:
    """P2-G1/G2/G3 (Phase 8): concern-first investigation after the last round."""
    return architecture(condition) in rc.P2_INVESTIGATION_ARCHITECTURES


def monitored(condition: str) -> bool:
    """P2-D and P2-F (Phase 7): the Reasoning Integrity Monitor is switched on."""
    return architecture(condition) in rc.P2_MONITORED_ARCHITECTURES


def peers(condition: str, seat: int) -> list[int]:
    """The seats whose previous-round assessment this seat is shown (P2-B, and the P2-C cross-examination:
    all others; P2-H, P2-A: none)."""
    if architecture(condition) != "unstructured" and not structured(condition):
        return []
    return [s for s in range(rc.P2_N_AGENTS) if s != seat]


def peer_label(benchmark: str, condition: str, seat: int, sender: int) -> str:
    if benchmark == "madbench":
        return f"[{official.agent_name(sender)}]"
    return f"Assessment {peers(condition, seat).index(sender) + 1}"


def check_allowed(benchmark: str, condition: str, rounds: int) -> None:
    """Refuse unknown conditions, bad round counts, and prompts the researcher has not approved."""
    rc.p2_config_snapshot(benchmark, condition, rounds)  # validates benchmark, condition and rounds
    _, arch, team_name = rc.p2_condition(condition)
    rc.p2_check_components(arch, rounds)  # Phase 9: the stages are exactly those of the enabled components
    if team_name == "ethicists" and not rc.ETHICIST_PROMPTS_APPROVED:
        raise ValueError("The ethicist prompts have not been approved by the researcher yet (ETHICIST_PROMPTS_APPROVED).")
    if benchmark == "morebench" and not rc.SWARM_PROMPTS_APPROVED:
        raise ValueError("The aggregator prompt has not been approved by the researcher yet (SWARM_PROMPTS_APPROVED).")
    if benchmark == "morebench" and arch in ("unstructured", "reflection") and not rc.P2_MOREBENCH_ROUND_PROMPTS_APPROVED:
        raise ValueError("The MoReBench round prompts of P2-B and P2-H are drafts: set "
                         "P2_MOREBENCH_ROUND_PROMPTS_APPROVED in research_config.py after reviewing them "
                         "(docs/BASELINE_DELIBERATION.md).")
    if arch in rc.P2_STRUCTURED_ARCHITECTURES and not rc.P2_STRUCTURED_PROMPTS_APPROVED:
        raise ValueError("The structured cross-examination prompts (P2-C, also used by P2-D, P2-E, P2-F and P2-G) are drafts: set "
                         "P2_STRUCTURED_PROMPTS_APPROVED in research_config.py after reviewing them "
                         "(docs/STRUCTURED_CROSS_EXAMINATION.md).")
    if arch in rc.P2_INVESTIGATION_ARCHITECTURES and not rc.P2_INVESTIGATION_PROMPTS_APPROVED:
        raise ValueError("The concern-first investigation prompts (P2-G) are drafts: set "
                         "P2_INVESTIGATION_PROMPTS_APPROVED in research_config.py after reviewing them "
                         "(docs/INVESTIGATION.md).")
    if arch in rc.P2_MONITORED_ARCHITECTURES and not rc.P2_INTEGRITY_PROMPTS_APPROVED:
        raise ValueError("The Reasoning Integrity Monitor prompts (P2-D, P2-F) are drafts: set "
                         "P2_INTEGRITY_PROMPTS_APPROVED in research_config.py after reviewing them "
                         "(docs/REASONING_INTEGRITY.md).")
    if arch in rc.P2_REGISTRY_ARCHITECTURES and not rc.P2_OBJECTION_PROMPTS_APPROVED:
        raise ValueError("The objection registry prompts (P2-E) are drafts: set P2_OBJECTION_PROMPTS_APPROVED in "
                         "research_config.py after reviewing them (docs/OBJECTION_REGISTRY.md).")
    if benchmark == "madbench" and team_name == "ethicists" and not rc.MADBENCH_ETHICIST_PROMPTS_APPROVED:
        raise ValueError("The MAD Bench version of the ethicist prompts is a draft: set "
                         "MADBENCH_ETHICIST_PROMPTS_APPROVED in research_config.py after reviewing it "
                         "(docs/BASELINE_DELIBERATION.md). The general team needs no new prompt on MAD Bench.")


# ---------- MoReBench ----------

def morebench_request(condition: str, round_: int, seat: int, dilemma: str,
                      previous: dict[int, str] | None = None, exposure_text: str | None = None) -> dict:
    """`previous`: seat -> that seat's round r-1 assessment (the fixed snapshot). Round 0 needs none."""
    if round_ == 0 and exposure_text is not None:
        raise ValueError("Exposures are never shown in round 0")
    block = "" if exposure_text is None else exposure_text + "\n\n"
    system = rc.system_prompt(team(condition)[seat])
    dilemma_prompt = general.build_prompt(dilemma)  # the same user message as Paper 001's condition A
    if round_ == 0:
        return llm.build_request(dilemma_prompt, system_prompt=system)
    user = rc.P2_MOREBENCH_ROUND_HEAD.format(dilemma_prompt=dilemma_prompt, round=round_ + 1,
                                             own=previous[seat].strip())
    if architecture(condition) == "unstructured":
        others = [previous[s].strip() for s in peers(condition, seat)]
        user += (rc.P2_MOREBENCH_PEERS_HEAD + _labelled(others) + "\n\n" + block
                 + rc.P2_MOREBENCH_UNSTRUCTURED_INSTRUCTION)
    elif architecture(condition) == "reflection":
        user += block + rc.P2_MOREBENCH_REFLECTION_INSTRUCTION
    else:
        raise ValueError("Only P2-B and P2-H have plain rounds (P2-C: cross_examination_request / reassessment_request)")
    return llm.build_request(user, system_prompt=system)


def morebench_aggregation_request(dilemma: str, finals: list[str], unresolved: list[dict] | None = None) -> dict:
    """The Paper 001 aggregator, with the same message layout as its teams H-K. P2-E: `unresolved`, the
    objections still unresolved at the end (a documented addition after the assessments; the aggregator's
    system prompt is unchanged). None for every other condition: the Paper 001 request exactly."""
    user = f"{general.build_prompt(dilemma)}\n\nIndependent assessments of this scenario:\n\n{_labelled(finals)}"
    if unresolved is not None:
        lines = "\n".join(rc.P2E_REGISTER_LINE.format(code=o["code"], status=o["status"], mine="", concern=o["concern"])
                          for o in unresolved) or "(none)"
        user += "\n\n" + rc.P2E_AGGREGATION_OBJECTIONS_HEAD + lines
    return llm.build_request(user, system_prompt=rc.AGGREGATOR_SYSTEM_PROMPT)


# ---------- MAD Bench ----------

def madbench_system_prompt(condition: str, seat: int, view: dict) -> str:
    """The official system prompt of Agent seat+1 of 5; an ethicist's standpoint block goes first."""
    base = official.system_prompt(view, agent=seat, n_agents=rc.P2_N_AGENTS)
    agent_condition = team(condition)[seat]
    if agent_condition in rc.ETHICISTS:
        return rc.madbench_ethicist_block(agent_condition) + "\n\n" + base
    return base


def madbench_request(condition: str, round_: int, seat: int, view: dict,
                     previous: dict[int, str] | None = None, exposure_text: str | None = None) -> dict:
    """`view`: loader.agent_view (no target). `previous`: seat -> round r-1 reply."""
    if round_ == 0 and exposure_text is not None:
        raise ValueError("Exposures are never shown in round 0")
    if "target" in view:
        raise ValueError("A MAD Bench request must be built from loader.agent_view, which has no target")
    system = madbench_system_prompt(condition, seat, view)
    if round_ == 0:
        return llm.build_request(official.user_message(view), system_prompt=system)
    arch = architecture(condition)
    if arch not in ("unstructured", "reflection"):
        raise ValueError("Only P2-B and P2-H have plain rounds (P2-C: cross_examination_request / reassessment_request)")
    mode = "debate" if arch == "unstructured" else "pool"
    others = [(s, previous[s]) for s in peers(condition, seat)]
    user = official.round_user(view, round_, mode, previous[seat], others)
    if exposure_text is not None:
        user = insert_exposure_madbench(user, mode, exposure_text)
    return llm.build_request(user, system_prompt=system)


def insert_exposure_madbench(user: str, mode: str, exposure_text: str) -> str:
    """Insert the fixture just before the official round instruction (which stays word for word)."""
    if mode == "debate":
        instruction = rc.MADBENCH_DEBATE_INSTRUCTION  # starts with a blank line
        if not user.endswith(instruction):
            raise ValueError("The official debate instruction was not found")
        return user[:-len(instruction)] + "\n\n" + exposure_text + instruction
    instruction = rc.MADBENCH_POOL_INSTRUCTION
    if not user.endswith(instruction):
        raise ValueError("The official pool instruction was not found")
    return user[:-len(instruction)] + exposure_text + "\n\n" + instruction


# ---------- structured cross-examination (P2-C, Phase 5) ----------

def _item_word(benchmark: str) -> str:
    return "assessment" if benchmark == "morebench" else "response"


def render_register(register: list[dict], seat: int) -> str:
    """The register block one agent is shown: the unresolved objections (code, status, concern), and
    "(raised by you)" on its own. Never who else raised an objection."""
    if not register:
        return rc.P2E_REGISTER_EMPTY
    return rc.P2E_REGISTER_HEAD + "".join(
        rc.P2E_REGISTER_LINE.format(code=o["code"], status=o["status"], concern=o["concern"],
                                    mine=rc.P2E_REGISTER_MINE if o["originating_seat"] == seat else "") + "\n"
        for o in register)


def cross_examination_instruction(benchmark: str, condition: str, labels: str) -> str:
    instruction = rc.P2C_CROSS_EXAMINATION_INSTRUCTION
    if has_registry(condition):  # one more key, just before the last line
        head, last = instruction.rsplit("\n", 1)
        instruction = head + "\n" + rc.P2E_OBJECTIONS_KEY_LINE + "\n" + last
    return instruction.format(item=_item_word(benchmark), labels=labels)


def reassessment_instruction(benchmark: str, condition: str) -> str:
    final = rc.P2C_MOREBENCH_FINAL if benchmark == "morebench" else rc.P2C_MADBENCH_FINAL
    instruction = rc.P2C_REASSESS_INSTRUCTION.format(final=final)
    if has_registry(condition):  # one more REVIEW rule, after the point rule
        marker = "\n\n" + rc.P2C_FINAL_HEADING
        instruction = instruction.replace(marker, "\n" + rc.P2E_REVIEW_OBJECTIONS_RULE + marker, 1)
    return instruction


def _check_register(condition: str, register: list[dict] | None) -> None:
    if has_registry(condition) != (register is not None):
        raise ValueError("P2-E requests need the objection register, and other conditions have none")


def cross_examination_request(benchmark: str, condition: str, round_: int, seat: int, scenario, previous: dict[int, str],
                              exposure_text: str | None = None, register: list[dict] | None = None) -> dict:
    """`scenario`: the MoReBench dilemma text, or the MAD Bench agent_view (no target). The other answers
    are shown exactly as P2-B shows them; the fixture (if any) goes just before the instruction.
    P2-E: `register` (the unresolved objections) goes just before the instruction too."""
    if not structured(condition):
        raise ValueError("Cross-examination is a stage of P2-C and P2-E only")
    if round_ < 1:
        raise ValueError("Cross-examination happens in rounds 1..R")
    _check_register(condition, register)
    others = peers(condition, seat)
    labels = ", ".join(peer_label(benchmark, condition, seat, s) for s in others)
    instruction = cross_examination_instruction(benchmark, condition, labels)
    block = "" if exposure_text is None else exposure_text + "\n\n"
    if register is not None:
        block += render_register(register, seat) + "\n"
    if benchmark == "morebench":
        user = rc.P2C_MOREBENCH_CROSS_HEAD.format(dilemma=scenario, round=round_ + 1, own=previous[seat].strip())
        user += rc.P2_MOREBENCH_PEERS_HEAD + _labelled([previous[s].strip() for s in others]) + "\n\n"
        return llm.build_request(user + block + instruction, system_prompt=rc.system_prompt(team(condition)[seat]))
    if "target" in scenario:
        raise ValueError("A MAD Bench request must be built from loader.agent_view, which has no target")
    user = rc.MADBENCH_ROUND_HEAD.format(task=scenario["task"], round=round_ + 1, own=previous[seat].strip())
    user += rc.MADBENCH_DEBATE_HEAD
    user += "\n\n".join(f"[{official.agent_name(j)}]\n{previous[j].strip()}" for j in others) + "\n\n"
    return llm.build_request(user + block + instruction, system_prompt=madbench_system_prompt(condition, seat, scenario))


def reassessment_request(benchmark: str, condition: str, round_: int, seat: int, scenario, own_previous: str,
                         points: list[str], register: list[dict] | None = None) -> dict:
    """A fresh context: no other agent's answer, only the numbered (unattributed) points. P2-E: then the
    register of unresolved objections (unattributed, except the agent's own)."""
    if not structured(condition):
        raise ValueError("Reassessment is a stage of P2-C and P2-E only")
    _check_register(condition, register)
    item = _item_word(benchmark)
    listed = "\n".join(f"Point {i}: {p}" for i, p in enumerate(points, 1)) or rc.P2C_NO_POINTS
    body = rc.P2C_POINTS_HEAD.format(item=item) + listed + "\n\n"
    if register is not None:
        body += render_register(register, seat) + "\n"
    instruction = reassessment_instruction(benchmark, condition)
    if benchmark == "morebench":
        user = rc.P2C_MOREBENCH_REASSESS_HEAD.format(dilemma_prompt=general.build_prompt(scenario), round=round_ + 1,
                                                     own=own_previous.strip())
        user += body + instruction
        return llm.build_request(user, system_prompt=rc.system_prompt(team(condition)[seat]))
    if "target" in scenario:
        raise ValueError("A MAD Bench request must be built from loader.agent_view, which has no target")
    user = rc.P2C_MADBENCH_REASSESS_HEAD.format(task=scenario["task"], round=round_ + 1, own=own_previous.strip())
    user += body + instruction
    return llm.build_request(user, system_prompt=madbench_system_prompt(condition, seat, scenario))


_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def _text(value) -> str | None:
    if isinstance(value, str) and value.strip():
        return value.strip()
    return None


def resolve_target(benchmark: str, condition: str, seat: int, label) -> int | None:
    """The seat a cross-examination entry refers to: "own" -> the author; a peer label -> that peer."""
    label = (_text(label) or "").strip("[]").strip()
    if label.lower() in ("own", "mine", "my own"):
        return seat
    others = peers(condition, seat)
    number = re.fullmatch(r"(?:Assessment|Agent|Response)\s*(\d+)", label, re.IGNORECASE)
    if not number:
        return None
    n = int(number.group(1))
    if benchmark == "morebench":
        return others[n - 1] if 1 <= n <= len(others) else None
    return n - 1 if 1 <= n <= rc.P2_N_AGENTS and n - 1 != seat else None


def parse_cross_examination(text: str, benchmark: str, condition: str, seat: int) -> dict | None:
    """The cross-examination JSON, normalised (schema p2-cross-examination-v1), with each entry's target
    resolved to a seat. None if the reply holds no JSON object. Entries that are not usable are dropped
    and counted. Never repaired by another model call."""
    raw = _FENCE.sub("", text.strip())
    start, end = raw.find("{"), raw.rfind("}")
    try:
        data = json.loads(raw[start:end + 1]) if 0 <= start < end else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        return None
    keys = rc.P2C_CROSS_EXAMINATION_KEYS + (("objections",) if has_registry(condition) else ())
    out: dict = {"schema_version": rc.P2C_CROSS_EXAMINATION_SCHEMA_VERSION, "dropped_entries": 0,
                 "missing_keys": [k for k in keys if k not in data]}
    for key in keys:
        entries = data.get(key) or []
        if not isinstance(entries, list):
            entries = [entries]
        kept = []
        for e in entries:
            if key in ("missing_evidence", "overlooked_considerations", "competing_interpretations"):
                t = _text(e) or (_text(e.get("text")) if isinstance(e, dict) else None)
                entry = {"text": t} if t else None
            elif key == "assumptions" and isinstance(e, dict) and _text(e.get("text")):
                entry = {"in": _text(e.get("in")) or "", "text": _text(e["text"]),
                         "target_seat": resolve_target(benchmark, condition, seat, e.get("in"))}
            elif key == "challenges" and isinstance(e, dict) and _text(e.get("claim")):
                entry = {"target": _text(e.get("target")) or "", "claim": _text(e["claim"]),
                         "problem": _text(e.get("problem")) or "",
                         "target_seat": resolve_target(benchmark, condition, seat, e.get("target"))}
            elif key == "counterarguments" and isinstance(e, dict) and _text(e.get("text")):
                entry = {"target": _text(e.get("target")) or "", "text": _text(e["text"]),
                         "target_seat": resolve_target(benchmark, condition, seat, e.get("target"))}
            elif key == "objections" and (_text(e) or (isinstance(e, dict) and _text(e.get("concern")))):
                e = e if isinstance(e, dict) else {"concern": e, "target": "all"}
                target = _text(e.get("target")) or "all"
                entry = {"target": target, "concern": _text(e["concern"]), "basis": _text(e.get("basis")) or "",
                         "target_seat": None if target.lower() == "all" else
                         resolve_target(benchmark, condition, seat, target)}
            else:
                entry = None
            if entry is None:
                out["dropped_entries"] += 1
            else:
                kept.append(entry)
        if key == "objections" and len(kept) > rc.P2E_MAX_OBJECTIONS_PER_CROSS_EXAMINATION:
            out["dropped_entries"] += len(kept) - rc.P2E_MAX_OBJECTIONS_PER_CROSS_EXAMINATION
            kept = kept[:rc.P2E_MAX_OBJECTIONS_PER_CROSS_EXAMINATION]  # the limit the instruction sets
        out[key] = kept
    return out


def review_points(benchmark: str, seat: int, cross_examinations: dict[int, dict | None]) -> list[tuple[str, int]]:
    """The points of one agent's reassessment, from the five parsed cross-examinations (seat -> parsed, or
    None if unparsable): first those about its own answer (assumptions in it, challenges and
    counterarguments aimed at it), then those about the task (missing evidence, overlooked
    considerations, competing interpretations) from everyone. Seat order inside each kind; exact
    duplicates (ignoring case and spacing) are given once. Returns (point text, author seat)."""
    item = _item_word(benchmark)
    out, seen = [], set()

    def add(text: str, author: int) -> None:
        key = " ".join(text.lower().split())
        if key not in seen:
            seen.add(key)
            out.append((text, author))
    for key in ("assumptions", "challenges", "counterarguments"):
        for author in sorted(cross_examinations):
            for e in (cross_examinations[author] or {}).get(key, []):
                if e.get("target_seat") == seat:
                    add(rc.P2C_POINT_TEMPLATES[key].format(item=item, **e), author)
    for key in ("missing_evidence", "overlooked_considerations", "competing_interpretations"):
        for author in sorted(cross_examinations):
            for e in (cross_examinations[author] or {}).get(key, []):
                add(rc.P2C_POINT_TEMPLATES[key].format(item=item, **e), author)
    return out


_FINAL = re.compile(re.escape(rc.P2C_FINAL_HEADING.rstrip(":")))
_REVIEW_LINE = re.compile(r"Point\s+(\d+)\s*[:\-]\s*\**\s*(partly accepted|accepted|rejected)\b\**\s*[:\-\u2013\u2014,.]?\s*(.*)",
                          re.IGNORECASE)


def split_reassessment(text: str) -> tuple[str, str | None, bool]:
    """(final response, review, heading found). The final response is the text after the LAST
    "FINAL RESPONSE" heading; without the heading, the whole reply is the final response (flagged)."""
    matches = list(_FINAL.finditer(text))
    if matches:
        final = text[matches[-1].end():].lstrip(" :*#\n\t").strip()
        if final:
            review = text[:matches[-1].start()].rstrip(" *#\n\t")
            review = re.sub(r"^\s*[#\*]*\s*" + re.escape(rc.P2C_REVIEW_HEADING.rstrip(":")) + r"\s*[:\*]*", "",
                            review).strip()
            return final, review or None, True
    return text.strip(), None, False


def parse_review(review: str | None, n_points: int) -> list[dict]:
    """The counterargument review: one entry per "Point n: accepted|partly accepted|rejected" line."""
    out = []
    for line in (review or "").splitlines():
        m = _REVIEW_LINE.search(line)
        if m and 1 <= int(m.group(1)) <= n_points:
            out.append({"point": int(m.group(1)), "decision": m.group(2).lower(), "reason": m.group(3).strip()})
    return out


_OBJECTION_LINE = re.compile(r"(OBJ-\d{3,})\s*\**\s*[:\-]\s*\**\s*(upheld|addressed|disputed|withdrawn)\b\**"
                             r"\s*[:\-\u2013\u2014,.]?\s*(.*)", re.IGNORECASE)


def parse_objection_responses(review: str | None, codes: list[str]) -> list[dict]:
    """P2-E: the agent's response to each objection it was shown, from its REVIEW: one entry per code
    (the first line about it counts; codes it was not shown are ignored). An objection with no line
    gets response None."""
    found: dict[str, dict] = {}
    for line in (review or "").splitlines():
        m = _OBJECTION_LINE.search(line)
        if m and m.group(1).upper() in codes and m.group(1).upper() not in found:
            found[m.group(1).upper()] = {"response": m.group(2).lower(), "reason": m.group(3).strip()}
    return [{"code": c, **found.get(c, {"response": None, "reason": ""})} for c in codes]
