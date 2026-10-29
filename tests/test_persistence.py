"""Tests for persistence."""

from __future__ import annotations

from src.models import Message, Round, Session
from src.persistence import PersistenceManager


def test_save_markdown_creates_file(tmp_path):
    session = Session(topic="Hello world topic")
    pm = PersistenceManager(str(tmp_path))
    path = pm.save_markdown(session)
    assert path.exists()
    content = path.read_text(encoding="utf-8")
    assert "Hello world topic" in content
    assert session.session_id in content
    assert "Consensus Status" in content


def test_no_session_overwrites(tmp_path):
    pm = PersistenceManager(str(tmp_path))
    s1 = Session(topic="topic")
    s2 = Session(topic="topic")
    p1 = pm.save_markdown(s1)
    p2 = pm.save_markdown(s2)
    assert p1 != p2  # unique session id in filename


def test_save_markdown_includes_rounds_and_consensus(tmp_path):
    session = Session(topic="topic")
    r = Round(round_number=1)
    r.messages.append(
        Message(
            round_number=1,
            agent_id="a1",
            agent_name="Agent 1",
            agent_role="subordinate",
            content="I agree.",
        )
    )
    session.rounds.append(r)
    pm = PersistenceManager(str(tmp_path))
    content = pm.save_markdown(session).read_text(encoding="utf-8")
    assert "Round 1" in content
    assert "Agent 1" in content