"""Manager agent implementation."""

from __future__ import annotations

from typing import List, Optional

from .agent import AgentIdentity, BaseAgent
from .ai_provider import AIProvider, GenerationResult


class ManagerAgent(BaseAgent):
    """Manager agent: moderates discussion, prepares briefings, tracks disagreements."""

    def __init__(self, identity: AgentIdentity, persona: str, provider: AIProvider):
        super().__init__(identity, persona, provider)
        self.disagreements: List[str] = []
        self.briefing: Optional[str] = None

    def prepare_briefing(self, topic: str) -> GenerationResult:
        """Analyze the topic and prepare a briefing for the discussion team."""
        prompt = (
            f"Discussion Topic:\n{topic}\n\n"
            "As the manager, analyze this topic and prepare a briefing for the discussion team. "
            "Identify the key issues, questions to address, potential gaps, and areas where "
            "disagreement is likely. Keep the briefing concise and actionable."
        )
        result = self.generate(prompt)
        self.briefing = result.content
        return result

    def track_disagreement(self, description: str) -> None:
        self.disagreements.append(description)

    def summarize_round(self, round_number: int, messages: List) -> GenerationResult:
        """Ask the manager to summarize a completed round."""
        formatted = "\n".join(
            f"- {getattr(m, 'agent_name', '?')} ({getattr(m, 'agent_role', '?')}): {getattr(m, 'content', '')}"
            for m in messages
        )
        prompt = (
            f"Discussion Round {round_number} (Manager Summary).\n\n"
            f"Messages:\n{formatted}\n\n"
            "As the manager, briefly summarize this round, note any unresolved issues or "
            "disagreements, and state what should be addressed next."
        )
        return self.generate(prompt)