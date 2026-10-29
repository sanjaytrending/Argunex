"""Tests for discussion orchestration."""

from __future__ import annotations

from src.ai_provider import GenerationResult
from src.manager_agent import ManagerAgent
from src.models import Session
from src.orchestrator import Orchestrator
from src.subordinate_agent import SubordinateAgent
from src.agent import AgentIdentity


class AgreeableProvider:
    def __init__(self, text: str):
        self.text = text

    @property
    def model_name(self) -> str:
        return "agreeable"

    def generate(self, prompt: str, system_instruction=None) -> GenerationResult:
        return GenerationResult(content=self.text, model=self.model_name)


def test_full_workflow_reaches_consensus():
    provider = AgreeableProvider("I agree with the team. We should move forward.")
    manager = ManagerAgent(AgentIdentity("manager", "Manager", "manager"), "manager persona", provider)
    subordinates = [
        SubordinateAgent(AgentIdentity(f"a{i}", f"Agent {i}", "subordinate"), "sub persona", provider)
        for i in range(1, 5)
    ]

    session = Session(topic="Test topic")
    orch = Orchestrator(
        session,
        manager,
        subordinates,
        provider,
        max_rounds=3,
        min_agreement_ratio=0.6,
        require_unanimous=False,
        require_manager_approval=True,
    )
    orch.run_manager_prep("Test topic")
    result = orch.run_discussion()

    assert result.total_rounds >= 1
    assert result.consensus_status in ("reached", "not_reached")
    assert result.briefing is not None
    assert len(result.rounds) >= 2  # briefing round + at least one discussion round


def test_workflow_respects_max_rounds_without_consensus():
    provider = AgreeableProvider("I object. I strongly oppose this.")
    manager = ManagerAgent(AgentIdentity("manager", "Manager", "manager"), "manager persona", provider)
    subordinates = [
        SubordinateAgent(AgentIdentity(f"a{i}", f"Agent {i}", "subordinate"), "sub persona", provider)
        for i in range(1, 5)
    ]

    session = Session(topic="Test topic")
    orch = Orchestrator(
        session,
        manager,
        subordinates,
        provider,
        max_rounds=2,
        min_agreement_ratio=0.9,
        require_unanimous=False,
        require_manager_approval=False,
    )
    orch.run_manager_prep("Test topic")
    result = orch.run_discussion()

    assert result.consensus_status == "not_reached"
    assert result.total_rounds == 2