"""End-to-end tests with mocks."""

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


def test_e2e_full_workflow_with_mocks():
    provider = AgreeableProvider("I agree with the team. We should move forward.")
    manager = ManagerAgent(AgentIdentity("manager", "Manager", "manager"), "manager persona", provider)
    subordinates = [
        SubordinateAgent(AgentIdentity(f"a{i}", f"Agent {i}", "subordinate"), "sub persona", provider)
        for i in range(1, 5)
    ]

    session = Session(topic="E2E topic")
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
    orch.run_manager_prep("E2E topic")
    result = orch.run_discussion()

    # One command executes the complete workflow.
    assert result.total_rounds >= 1
    assert result.consensus_status in ("reached", "not_reached")
    assert result.briefing is not None
    # Terminal summary information is derivable from the session.
    assert result.topic == "E2E topic"