"""Consensus evaluation logic."""

from __future__ import annotations

from typing import List

from .models import ConsensusEvaluation, Message, Round


# Keywords used to heuristically estimate agreement / dissent from message text.
_AGREEMENT_KEYWORDS = (
    "agree",
    "consensus",
    "concur",
    "support",
    "yes",
    "acceptable",
    "aligned",
    "endorsed",
)
_DISAGREEMENT_KEYWORDS = (
    "disagree",
    "object",
    "oppose",
    "no,",
    "concern",
    "problem",
    "issue",
    "not acceptable",
    "rejected",
)


def evaluate_consensus(
    round_obj: Round,
    agent_ids: List[str],
    min_agreement_ratio: float = 0.6,
    require_unanimous: bool = False,
    require_manager_approval: bool = True,
) -> ConsensusEvaluation:
    """Evaluate whether consensus has been reached after a round.

    Criteria are explicit and agreement is not forced:
      1. Every expected agent contributed at least one message.
      2. (Optional) The manager provided a summary/message.
      3. The heuristic agreement ratio meets the configured threshold.
      4. (Optional) Unanimous agreement when required.
    """
    criteria_met: List[str] = []
    criteria_missing: List[str] = []

    round_messages = round_obj.messages
    contributing_agents = {m.agent_id for m in round_messages if m.content.strip()}

    # Criterion 1: all expected agents contributed.
    if set(agent_ids) <= contributing_agents:
        criteria_met.append("all_agents_contributed")
    else:
        criteria_missing.append("all_agents_contributed")

    # Criterion 2: manager summary / approval when required.
    if require_manager_approval:
        manager_messages = [
            m for m in round_messages if m.agent_role == "manager" and m.content.strip()
        ]
        if manager_messages:
            criteria_met.append("manager_summary_provided")
        else:
            criteria_missing.append("manager_summary_provided")

    # Criterion 3: heuristic agreement ratio.
    agreement_ratio = _estimate_agreement(round_messages, agent_ids)
    if agreement_ratio >= min_agreement_ratio:
        criteria_met.append("agreement_ratio_sufficient")
    else:
        criteria_missing.append("agreement_ratio_sufficient")

    # Criterion 4: unanimous agreement when required.
    if require_unanimous:
        if agreement_ratio >= 1.0:
            criteria_met.append("unanimous_agreement")
        else:
            criteria_missing.append("unanimous_agreement")

    reached = len(criteria_missing) == 0
    dissenting = _identify_dissenters(round_messages, agent_ids)
    summary = _build_summary(reached, agreement_ratio, contributing_agents, agent_ids)

    return ConsensusEvaluation(
        reached=reached,
        criteria_met=criteria_met,
        criteria_missing=criteria_missing,
        summary=summary,
        round_number=round_obj.round_number,
        dissenting_agent_ids=dissenting,
    )


def _estimate_agreement(messages: List[Message], agent_ids: List[str]) -> float:
    """Heuristically estimate agreement ratio from message content."""
    if not agent_ids:
        return 0.0
    scores: List[float] = []
    for agent_id in agent_ids:
        agent_messages = [m for m in messages if m.agent_id == agent_id]
        if not agent_messages:
            scores.append(0.0)
            continue
        text = " ".join(m.content for m in agent_messages).lower()
        agree = sum(text.count(keyword) for keyword in _AGREEMENT_KEYWORDS)
        disagree = sum(text.count(keyword) for keyword in _DISAGREEMENT_KEYWORDS)
        total = agree + disagree
        scores.append((agree / total) if total > 0 else 0.5)
    return sum(scores) / len(scores)


def _identify_dissenters(messages: List[Message], agent_ids: List[str]) -> List[str]:
    dissenters: List[str] = []
    for agent_id in agent_ids:
        agent_messages = [m for m in messages if m.agent_id == agent_id]
        text = " ".join(m.content for m in agent_messages).lower()
        if any(keyword in text for keyword in _DISAGREEMENT_KEYWORDS):
            dissenters.append(agent_id)
    return dissenters


def _build_summary(reached: bool, ratio: float, contributing: set, all_ids: List[str]) -> str:
    status = "reached" if reached else "not reached"
    return (
        f"Consensus {status} (agreement estimate {ratio:.0%}). "
        f"{len(contributing)}/{len(all_ids)} agents contributed."
    )