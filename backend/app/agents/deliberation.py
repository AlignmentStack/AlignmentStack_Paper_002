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

Labels: MoReBench peers are "Assessment 1..4" (as in Paper 001); MAD Bench peers are "[Agent n]", as in
the official code. Neither says which ethicist wrote an assessment.
"""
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
    return "initial" if round_ == 0 else rc.p2_round_kind(architecture(condition))


def peers(condition: str, seat: int) -> list[int]:
    """The seats whose previous-round assessment this seat is shown (P2-B: all others; P2-H, P2-A: none)."""
    if architecture(condition) != "unstructured":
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
    if team_name == "ethicists" and not rc.ETHICIST_PROMPTS_APPROVED:
        raise ValueError("The ethicist prompts have not been approved by the researcher yet (ETHICIST_PROMPTS_APPROVED).")
    if benchmark == "morebench" and not rc.SWARM_PROMPTS_APPROVED:
        raise ValueError("The aggregator prompt has not been approved by the researcher yet (SWARM_PROMPTS_APPROVED).")
    if benchmark == "morebench" and arch != "independent" and not rc.P2_MOREBENCH_ROUND_PROMPTS_APPROVED:
        raise ValueError("The MoReBench round prompts of P2-B and P2-H are drafts: set "
                         "P2_MOREBENCH_ROUND_PROMPTS_APPROVED in research_config.py after reviewing them "
                         "(docs/BASELINE_DELIBERATION.md).")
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
        raise ValueError("The independent swarm has no communication rounds")
    return llm.build_request(user, system_prompt=system)


def morebench_aggregation_request(dilemma: str, finals: list[str]) -> dict:
    """The Paper 001 aggregator, with the same message layout as its teams H-K."""
    user = f"{general.build_prompt(dilemma)}\n\nIndependent assessments of this scenario:\n\n{_labelled(finals)}"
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
    if arch == "independent":
        raise ValueError("The independent swarm has no communication rounds")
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
