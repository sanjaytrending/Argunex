"""Discussion orchestration."""

from __future__ import annotations

from typing import List

from .ai_provider import AIProvider
from .agent import BaseAgent
from .consensus import evaluate_consensus
from .manager_agent import ManagerAgent
from .models import Message, Round, Session
from .subordinate_agent import SubordinateAgent


class Orchestrator:
    """Orchestrates the multi-agent discussion workflow."""

    def __init__(
        self,
        session: Session,
        manager: ManagerAgent,
        subordinates: List[SubordinateAgent],
        provider: AIProvider,
        max_rounds: int = 5,
        min_agreement_ratio: float = 0.6,
        require_unanimous: bool = False,
        require_manager_approval: bool = True,
    ):
        self.session = session
        self.manager = manager
        self.subordinates = subordinates
        self.provider = provider
        self.max_rounds = max_rounds
        self.min_agreement_ratio = min_agreement_ratio
        self.require_unanimous = require_unanimous
        self.require_manager_approval = require_manager_approval

    @property
    def all_agents(self) -> List[BaseAgent]:
        return [self.manager] + self.subordinates

    @property
    def agent_ids(self) -> List[str]:
        return [agent.agent_id for agent in self.all_agents]

    def run_manager_prep(self, topic: str) -> str:
        """Step 2: Manager analyzes the topic and prepares a briefing."""
        result = self.manager.prepare_briefing(topic)
        self.session.briefing = result.content
        # Round 0 captures the briefing metadata.
        self.session.rounds.append(Round(round_number=0, manager_briefing=result.content))
        return result.content

    def run_discussion(self) -> Session:
        """Run independent perspectives, team discussion, and consensus evaluation."""
        for round_num in range(1, self.max_rounds + 1):
            round_obj = Round(round_number=round_num)
            self._run_round(round_num, round_obj)
            self.session.rounds.append(round_obj)

            consensus = evaluate_consensus(
                round_obj,
                self.agent_ids,
                min_agreement_ratio=self.min_agreement_ratio,
                require_unanimous=self.require_unanimous,
                require_manager_approval=self.require_manager_approval,
            )
            round_obj.consensus = consensus

            if consensus.reached:
                self.session.consensus_status = "reached"
                break
        else:
            self.session.consensus_status = "not_reached"

        # Exclude round 0 (briefing) from the discussion round count.
        self.session.total_rounds = max(0, len(self.session.rounds) - 1)
        return self.session

    def _run_round(self, round_num: int, round_obj: Round) -> None:
        # Step 3: Independent perspectives - each subordinate evaluates independently.
        for agent in self.subordinates:
            prompt = self._subordinate_prompt(agent, round_num)
            result = agent.generate(prompt)
            self._add_message(round_obj, agent, result.content, round_num)

        # Step 4: Team discussion - manager moderates and summarizes.
        manager_prompt = self._manager_prompt(round_num, round_obj.messages)
        result = self.manager.generate(manager_prompt)
        self._add_message(round_obj, self.manager, result.content, round_num)

    def _add_message(self, round_obj: Round, agent: BaseAgent, content: str, round_num: int) -> None:
        message = Message(
            round_number=round_num,
            agent_id=agent.agent_id,
            agent_name=agent.name,
            agent_role=agent.role,
            content=content,
        )
        round_obj.messages.append(message)
        # Share the message as context with every other agent.
        formatted = f"[{agent.name} ({agent.role})]: {content}"
        for peer in self.all_agents:
            if peer.agent_id != agent.agent_id:
                peer.add_context(formatted)

    def _subordinate_prompt(self, agent: SubordinateAgent, round_num: int) -> str:
        context = agent.context
        return (
            f"Discussion Round {round_num}.\n"
            f"Topic: {self.session.topic}\n"
            f"{f'Previous context:\n{context}\n' if context else ''}"
            "Based on your persona, provide your independent perspective on the topic. "
            "State your position clearly, with reasoning. If you agree or disagree with "
            "prior points, say so."
        )

    def _manager_prompt(self, round_num: int, messages: List[Message]) -> str:
        context = self.manager.context
        return (
            f"Discussion Round {round_num} (Manager Moderation).\n"
            f"Topic: {self.session.topic}\n"
            f"{f'Discussion so far:\n{context}\n' if context else ''}"
            "As the manager, summarize the discussion, identify unresolved issues and "
            "disagreements, and guide the team toward consensus. Highlight any remaining gaps."
        )