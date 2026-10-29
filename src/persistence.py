"""File persistence module for discussion transcripts."""

from __future__ import annotations

from pathlib import Path

from .exceptions import PersistenceError
from .models import Session


class PersistenceManager:
    """Manages saving discussion sessions to durable, human-readable files."""

    def __init__(self, output_directory: str = "output"):
        self.output_directory = Path(output_directory)
        try:
            self.output_directory.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise PersistenceError(
                f"Cannot create output directory {self.output_directory}: {exc}"
            ) from exc

    def session_path(self, session: Session, extension: str = "md") -> Path:
        safe_topic = "".join(
            c if c.isalnum() or c in ("-", "_", " ") else "_" for c in session.topic
        ).strip()[:50]
        filename = (
            f"{session.created_at.strftime('%Y%m%d_%H%M%S')}_"
            f"{session.session_id[:8]}_"
            f"{safe_topic.replace(' ', '_')}.{extension}"
        )
        return self.output_directory / filename

    def save_markdown(self, session: Session) -> Path:
        path = self.session_path(session, "md")
        try:
            content = self._render_markdown(session)
            self._atomic_write(path, content)
        except OSError as exc:
            raise PersistenceError(f"Failed to write transcript to {path}: {exc}") from exc
        return path

    @staticmethod
    def _atomic_write(path: Path, content: str) -> None:
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(content, encoding="utf-8")
        tmp.replace(path)
    def save_json(self, session: Session) -> Optional[Path]:
        """Optionally persist the session as JSON."""
        try:
            import json

            path = self.session_path(session, "json")
            payload = {
                "session_id": session.session_id,
                "topic": session.topic,
                "created_at": session.created_at.isoformat(),
                "consensus_status": session.consensus_status,
                "total_rounds": session.total_rounds,
                "briefing": session.briefing,
                "final_conclusion": session.final_conclusion,
                "rounds": [
                    {
                        "round_number": r.round_number,
                        "manager_briefing": r.manager_briefing,
                        "consensus": (
                            {
                                "reached": c.reached,
                                "criteria_met": c.criteria_met,
                                "criteria_missing": c.criteria_missing,
                                "summary": c.summary,
                                "dissenting_agent_ids": c.dissenting_agent_ids,
                            }
                            if c
                            else None
                        ),
                        "messages": [
                            {
                                "message_id": m.message_id,
                                "round_number": m.round_number,
                                "agent_id": m.agent_id,
                                "agent_name": m.agent_name,
                                "agent_role": m.agent_role,
                                "content": m.content,
                                "timestamp": m.timestamp.isoformat(),
                            }
                            for m in r.messages
                        ],
                    }
                    for r in session.rounds
                ],
            }
            self._atomic_write(path, json.dumps(payload, indent=2))
        except OSError as exc:
            raise PersistenceError(f"Failed to write JSON transcript to {path}: {exc}") from exc
        return path

    @staticmethod
    def _render_markdown(session: Session) -> str:
        lines = []
        lines.append("# BotTalk Discussion Transcript")
        lines.append("")
        lines.append(f"**Session ID:** {session.session_id}")
        lines.append(f"**Topic:** {session.topic}")
        lines.append(f"**Created:** {session.created_at.isoformat()}")
        lines.append(f"**Consensus Status:** {session.consensus_status}")
        lines.append(f"**Total Rounds:** {session.total_rounds}")
        lines.append("")
        lines.append("## Topic")
        lines.append("")
        lines.append(session.topic)
        lines.append("")

        if session.briefing:
            lines.append("## Manager Briefing")
            lines.append("")
            lines.append(session.briefing)
            lines.append("")

        lines.append("## Discussion Rounds")
        lines.append("")
        for round_obj in session.rounds:
            if round_obj.round_number == 0 and not round_obj.messages:
                continue  # briefing-only round already rendered above
            lines.append(f"### Round {round_obj.round_number}")
            lines.append("")
            if round_obj.manager_briefing and round_obj.round_number == 0:
                lines.append(f"*Briefing:* {round_obj.manager_briefing}")
                lines.append("")
            for msg in round_obj.messages:
                lines.append(
                    f"- **{msg.agent_name}** ({msg.agent_role}) [Round {msg.round_number}]:"
                )
                lines.append(f"  {msg.content}")
                lines.append("")
            if round_obj.consensus:
                c = round_obj.consensus
                lines.append(
                    f"**Consensus Evaluation:** {'reached' if c.reached else 'not reached'}"
                )
                lines.append(f"  Summary: {c.summary}")
                if c.criteria_missing:
                    lines.append(f"  Missing criteria: {', '.join(c.criteria_missing)}")
                if c.dissenting_agent_ids:
                    lines.append(f"  Dissenting agents: {', '.join(c.dissenting_agent_ids)}")
                lines.append("")

        if session.final_conclusion:
            lines.append("## Final Conclusion")
            lines.append("")
            lines.append(session.final_conclusion)
            lines.append("")

        return "\n".join(lines)


from typing import List, Optional  # noqa: E402