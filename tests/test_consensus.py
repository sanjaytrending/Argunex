"""Tests for consensus evaluation."""

from __future__ import annotations

from src.consensus import evaluate_consensus
from src.models import Message, Round


def _msg(agent_id: str, role: str, content: str) -> Message:
    return Message(
        round_number=1, agent_id=agent_id, agent_name=agent_id, agent_role=role, content=content
    )


def test_consensus_reached_when_all_criteria_met():
    agents = ["a1", "a2", "a3", "a4"]
    messages = [
        _msg("a1", "subordinate", "I agree with the proposal."),
        _msg("a2", "subordinate", "I concur and support this."),
        _msg("a3", "subordinate", "Yes, this is acceptable."),
        _msg("a4", "subordinate", "I support the conclusion."),
        _msg("manager", "manager", "Summary: we agree."),
    ]
    consensus = evaluate_consensus(
        Round(round_number=1, messages=messages),
        agents,
        min_agreement_ratio=0.6,
        require_unanimous=False,
        require_manager_approval=True,
    )
    assert consensus.reached is True


def test_consensus_not_reached_when_agent_missing():
    agents = ["a1", "a2"]
    messages = [_msg("a1", "subordinate", "I agree.")]
    consensus = evaluate_consensus(Round(round_number=1, messages=messages), agents)
    assert consensus.reached is False
    assert "all_agents_contributed" in consensus.criteria_missing


def test_consensus_not_reached_low_agreement():
    agents = ["a1", "a2"]
    messages = [
        _msg("a1", "subordinate", "I object to this proposal."),
        _msg("a2", "subordinate", "I strongly oppose this."),
    ]
    consensus = evaluate_consensus(
        Round(round_number=1, messages=messages), agents, require_manager_approval=False
    )
    assert consensus.reached is False
    assert "agreement_ratio_sufficient" in consensus.criteria_missing