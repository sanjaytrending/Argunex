"""Tests for agent abstractions."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.agent import AgentIdentity, BaseAgent, load_persona
from src.ai_provider import AIProvider, GenerationResult
from src.exceptions import PersonaError


class FakeProvider(AIProvider):
    """Minimal fake provider for agent tests."""

    def __init__(self, text: str = "fake response"):
        self.text = text
        self.calls = []

    @property
    def model_name(self) -> str:
        return "fake-model"

    def generate(self, prompt: str, system_instruction=None) -> GenerationResult:
        self.calls.append((prompt, system_instruction))
        return GenerationResult(content=self.text, model=self.model_name)


def test_base_agent_generate_uses_persona_as_system_instruction():
    provider = FakeProvider("ok")
    agent = BaseAgent(
        AgentIdentity("a1", "Agent One", "subordinate"), "You are helpful.", provider
    )
    result = agent.generate("Say hello.")
    assert result.content == "ok"
    assert provider.calls[0][1] == "You are helpful."


def test_agent_context_accumulation_and_clear():
    provider = FakeProvider("x")
    agent = BaseAgent(AgentIdentity("a1", "Agent One", "subordinate"), "p", provider)
    agent.add_context("ctx one")
    agent.add_context("ctx two")
    assert "ctx one" in agent.context
    assert "ctx two" in agent.context
    agent.clear_context()
    assert agent.context == ""


def test_agent_identity_properties():
    agent = BaseAgent(AgentIdentity("mgr", "Manager", "manager"), "persona", FakeProvider())
    assert agent.agent_id == "mgr"
    assert agent.name == "Manager"
    assert agent.role == "manager"


def test_load_persona_missing_file(tmp_path: Path):
    missing = tmp_path / "nope.md"
    with pytest.raises(PersonaError):
        load_persona(str(missing))


def test_load_persona_empty_file(tmp_path: Path):
    empty = tmp_path / "empty.md"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(PersonaError):
        load_persona(str(empty))


def test_load_persona_returns_content(tmp_path: Path):
    persona_file = tmp_path / "agent.md"
    persona_file.write_text("# Agent\nBe brave.", encoding="utf-8")
    assert load_persona(str(persona_file)) == "# Agent\nBe brave."