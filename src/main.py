"""Application entry point for BotTalk."""

from __future__ import annotations

import logging
import sys
from pathlib import Path
from typing import List, Tuple

from .agent import AgentIdentity, load_persona
from .ai_provider import AIProviderError, GeminiProvider
from .config import Config, load_config
from .manager_agent import ManagerAgent
from .models import Session
from .notification import NotificationManager
from .orchestrator import Orchestrator
from .persistence import PersistenceManager
from .subordinate_agent import SubordinateAgent

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger("botalk")

PERSONA_DIR = Path("personas")
TOPIC_PATH = Path("topic.md")
NUM_SUBORDINATES = 4


def load_topic(path: Path = TOPIC_PATH) -> str:
    if not path.exists():
        raise FileNotFoundError(f"Topic file not found: {path}")
    topic = path.read_text(encoding="utf-8").strip()
    if not topic:
        raise ValueError(f"Topic file is empty: {path}")
    return topic


def build_agents(provider: GeminiProvider) -> Tuple[ManagerAgent, List[SubordinateAgent]]:
    manager_persona = load_persona(str(PERSONA_DIR / "manager.md"))
    manager = ManagerAgent(
        AgentIdentity("manager", "Manager", "manager"),
        manager_persona,
        provider,
    )
    subordinates: List[SubordinateAgent] = []
    for i in range(1, NUM_SUBORDINATES + 1):
        persona = load_persona(str(PERSONA_DIR / f"agent_{i}.md"))
        subordinates.append(
            SubordinateAgent(
                AgentIdentity(f"agent_{i}", f"Agent {i}", "subordinate"),
                persona,
                provider,
            )
        )
    return manager, subordinates


def generate_final_conclusion(manager: ManagerAgent, session: Session) -> str:
    lines: List[str] = []
    lines.append("# Final Conclusion")
    lines.append("")
    lines.append(f"**Topic:** {session.topic}")
    lines.append(f"**Consensus Status:** {session.consensus_status}")
    lines.append(f"**Total Rounds:** {session.total_rounds}")
    lines.append("")

    if session.briefing:
        lines.append("## Manager Briefing")
        lines.append("")
        lines.append(session.briefing)
        lines.append("")

    if manager.disagreements:
        lines.append("## Disagreements Tracked")
        lines.append("")
        for disagreement in manager.disagreements:
            lines.append(f"- {disagreement}")
        lines.append("")

    lines.append("## Discussion Summary")
    lines.append("")
    for round_obj in session.rounds:
        if round_obj.round_number == 0:
            continue  # briefing-only round
        lines.append(f"### Round {round_obj.round_number}")
        for msg in round_obj.messages:
            lines.append(f"- **{msg.agent_name}** ({msg.agent_role}): {msg.content}")
        if round_obj.consensus:
            c = round_obj.consensus
            lines.append(
                f"  Consensus: {'reached' if c.reached else 'not reached'} - {c.summary}"
            )
        lines.append("")

    conclusion = "\n".join(lines)
    session.final_conclusion = conclusion
    return conclusion


def main() -> int:
    # Phase 1: load & validate configuration.
    try:
        config = load_config()
    except Exception as exc:
        logger.error("Configuration error: %s", exc)
        return 1

    try:
        api_keys = config.ai.get_rotated_keys()
    except Exception as exc:
        logger.error("API key error: %s", exc)
        return 1

    # Load topic.
    try:
        topic = load_topic()
    except Exception as exc:
        logger.error("Topic error: %s", exc)
        return 1

    logger.info("Topic: %s", topic)
    logger.info("Model: %s (provider: %s)", config.ai.model, config.ai.provider)
    logger.info("Configured API keys: %d", len(api_keys))

    provider = GeminiProvider(
        api_keys=api_keys,
        model=config.ai.model,
        temperature=config.ai.temperature,
        max_output_tokens=config.ai.max_output_tokens,
        top_p=config.ai.top_p,
        top_k=config.ai.top_k,
        time_interval=config.ai.time_interval,
        current_key_index=config.ai.current_key_index,
    )

    manager, subordinates = build_agents(provider)

    session = Session(topic=topic)
    orchestrator = Orchestrator(
        session,
        manager,
        subordinates,
        provider,
        max_rounds=config.discussion.max_rounds,
        min_agreement_ratio=config.discussion.consensus.min_agreement_ratio,
        require_unanimous=config.discussion.consensus.require_unanimous,
        require_manager_approval=config.discussion.consensus.require_manager_approval,
    )

    # Phase 3: run the discussion workflow.
    try:
        orchestrator.run_manager_prep(topic)
        logger.info("Manager briefing prepared.")
        orchestrator.run_discussion()
        logger.info(
            "Discussion complete (status=%s, rounds=%d)",
            session.consensus_status,
            session.total_rounds,
        )
    except AIProviderError as exc:
        logger.error("AI provider error during discussion: %s", exc)
        return 1

    # Final conclusion.
    conclusion = generate_final_conclusion(manager, session)

    # Phase 4: persist transcript.
    transcript_path: str = ""
    try:
        persistence = PersistenceManager(config.output.directory)
        md_path = persistence.save_markdown(session)
        transcript_path = str(md_path)
        logger.info("Transcript saved to %s", md_path)
    except Exception as exc:
        logger.error("Failed to save transcript: %s", exc)
        return 1

    # Phase 5: ntfy.sh notification (failure does not destroy the transcript).
    notification_sent = False
    if config.ntfy.enabled:
        notifier = NotificationManager(
            config.ntfy.enabled, config.ntfy.topic, config.ntfy.base_url
        )
        try:
            notification_sent = notifier.send(
                title=f"BotTalk: {session.topic[:60]}",
                message=conclusion[:2000],
            )
            if notification_sent:
                logger.info(
                    "Notification published to ntfy.sh topic '%s'", config.ntfy.topic
                )
            else:
                logger.info("Notification already sent for this session (no duplicate).")
        except Exception as exc:
            logger.warning("Notification failed (transcript preserved): %s", exc)

    # Phase 6: terminal summary.
    print("\n" + "=" * 60)
    print("BotTalk - Discussion Complete")
    print("=" * 60)
    print(f"Topic:        {session.topic}")
    print(f"Rounds:       {session.total_rounds}")
    print(f"Consensus:    {session.consensus_status}")
    print(f"Transcript:   {transcript_path}")
    print(
        f"Notification: {'sent' if notification_sent else 'skipped/disabled/failed'}"
    )
    print("=" * 60 + "\n")

    return 0


if __name__ == "__main__":
    sys.exit(main())
