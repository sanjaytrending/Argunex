"""Additional edge case tests for complete coverage."""

from __future__ import annotations

import pytest

from src.ai_provider import GenerationResult
from src.config import Config
from src.exceptions import ConfigurationError, PersistenceError
from src.manager_agent import ManagerAgent
from src.models import Message, Round, Session
from src.notification import NotificationManager
from src.orchestrator import Orchestrator
from src.persistence import PersistenceManager
from src.subordinate_agent import SubordinateAgent
from src.agent import AgentIdentity


class FixedProvider:
    def __init__(self, text: str):
        self.text = text

    @property
    def model_name(self) -> str:
        return "fixed"

    def generate(self, prompt: str, system_instruction=None) -> GenerationResult:
        return GenerationResult(content=self.text, model=self.model_name)


def test_persistence_save_markdown_round_trip(tmp_path):
    session = Session(topic="Remote work topic")
    pm = PersistenceManager(str(tmp_path))
    path = pm.save_markdown(session)
    content = path.read_text(encoding="utf-8")
    assert "Remote work topic" in content
    assert session.session_id in content
    assert "Consensus Status" in content


def test_notification_no_duplicates(mocker):
    mock_client = mocker.MagicMock()
    mock_response = mocker.MagicMock()
    mock_response.status_code = 200
    mock_client.post.return_value = mock_response
    mocker.patch("src.notification.httpx.Client", return_value=mock_client)

    nm = NotificationManager(enabled=True, topic="botalk-discussion")
    assert nm.send("title", "body") is True
    assert nm.send("title", "body") is False


def test_config_get_api_key_missing(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    config = Config()
    with pytest.raises(ConfigurationError):
        config.get_api_key()


def test_round_chronological_order():
    session = Session(topic="t")
    r1 = Round(round_number=1)
    r1.messages.append(
        Message(round_number=1, agent_id="a1", agent_name="a1", agent_role="subordinate", content="first")
    )
    r2 = Round(round_number=2)
    r2.messages.append(
        Message(round_number=2, agent_id="a2", agent_name="a2", agent_role="subordinate", content="second")
    )
    session.rounds = [r1, r2]
    all_msgs = session.all_messages
    assert all_msgs[0].content == "first"
    assert all_msgs[1].content == "second"


def test_persistence_invalid_output_directory_raises(tmp_path):
    bad_dir = tmp_path / "noperm"
    # Point output at a path that cannot be created (nested under a file).
    blocker = tmp_path / "blocker"
    blocker.write_text("x", encoding="utf-8")
    with pytest.raises(PersistenceError):
        PersistenceManager(str(blocker / "nested"))