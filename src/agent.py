"""Base agent abstraction."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import List, Optional

from .ai_provider import AIProvider, GenerationResult
from .exceptions import PersonaError


@dataclass
class AgentIdentity:
    agent_id: str
    name: str
    role: str  # "manager" or "subordinate"


class BaseAgent:
    """Base class for discussion agents."""

    def __init__(self, identity: AgentIdentity, persona: str, provider: AIProvider):
        self.identity = identity
        self.persona = persona
        self.provider = provider
        self._context: List[str] = []

    @property
    def agent_id(self) -> str:
        return self.identity.agent_id

    @property
    def name(self) -> str:
        return self.identity.name

    @property
    def role(self) -> str:
        return self.identity.role

    def add_context(self, text: str) -> None:
        self._context.append(text)

    def clear_context(self) -> None:
        self._context = []

    @property
    def context(self) -> str:
        return "\n\n".join(self._context)

    def generate(self, prompt: str) -> GenerationResult:
        full_prompt = self._build_prompt(prompt)
        return self.provider.generate(full_prompt, system_instruction=self.persona)

    def _build_prompt(self, prompt: str) -> str:
        if self._context:
            return f"## Context\n{self.context}\n\n## Task\n{prompt}"
        return prompt

    def __repr__(self) -> str:
        return (
            f"{self.__class__.__name__}(id={self.agent_id!r}, "
            f"name={self.name!r}, role={self.role!r})"
        )


def load_persona(path: str) -> str:
    """Load a persona from a markdown file, validating that it is non-empty."""
    if not os.path.exists(path):
        raise PersonaError(f"Persona file not found: {path}")
    with open(path, "r", encoding="utf-8") as handle:
        content = handle.read().strip()
    if not content:
        raise PersonaError(f"Persona file is empty: {path}")
    return content