"""Subordinate agent implementation."""

from __future__ import annotations

from .agent import AgentIdentity, BaseAgent
from .ai_provider import AIProvider


class SubordinateAgent(BaseAgent):
    """Subordinate agent: provides persona-driven reasoning in the discussion."""

    def __init__(self, identity: AgentIdentity, persona: str, provider: AIProvider):
        super().__init__(identity, persona, provider)