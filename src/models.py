"""Data models for session, messages, and rounds."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional
import uuid


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id() -> str:
    return uuid.uuid4().hex


@dataclass
class Message:
    """A single message in the discussion."""

    message_id: str = field(default_factory=_new_id)
    round_number: int = 0
    agent_id: str = ""
    agent_name: str = ""
    agent_role: str = ""  # "manager" or "subordinate"
    content: str = ""
    timestamp: datetime = field(default_factory=_now)


@dataclass
class ConsensusEvaluation:
    """Result of evaluating consensus after a round."""

    reached: bool = False
    criteria_met: List[str] = field(default_factory=list)
    criteria_missing: List[str] = field(default_factory=list)
    summary: str = ""
    round_number: int = 0
    dissenting_agent_ids: List[str] = field(default_factory=list)


@dataclass
class Round:
    """A single round of discussion."""

    round_number: int
    messages: List[Message] = field(default_factory=list)
    consensus: Optional[ConsensusEvaluation] = None
    manager_briefing: Optional[str] = None


@dataclass
class Session:
    """A complete discussion session."""

    session_id: str = field(default_factory=_new_id)
    topic: str = ""
    created_at: datetime = field(default_factory=_now)
    rounds: List[Round] = field(default_factory=list)
    briefing: Optional[str] = None
    final_conclusion: Optional[str] = None
    consensus_status: str = "pending"  # pending | reached | not_reached
    total_rounds: int = 0

    @property
    def all_messages(self) -> List[Message]:
        return [m for r in self.rounds for m in r.messages]