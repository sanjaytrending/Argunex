# BotTalk

Multi-Agent Discussion and Consensus Application

A Python application that runs a structured, multi-agent discussion using Google Gemini, evaluates consensus round by round, persists the transcript, and optionally broadcasts the conclusion to an ntfy.sh channel.

## Overview

BotTalk simulates a team of five agents — one Manager and four subordinates with distinct personas (Optimist, Skeptic, Pragmatist, Empath) — discussing a topic from `topic.md`. The Manager moderates, prepares a briefing, tracks disagreements, and the group works toward consensus over multiple rounds. When consensus is reached (or the maximum number of rounds is exhausted), a final conclusion is generated, the full transcript is saved to disk, and the result is optionally published to ntfy.sh.

## Architecture

```
BotTalk/
├── src/
│   ├── __init__.py
│   ├── config.py          # Configuration loading and validation
│   ├── exceptions.py      # Custom exceptions
│   ├── agent.py           # Base agent abstraction
│   ├── manager_agent.py   # Manager agent implementation
│   ├── subordinate_agent.py # Subordinate agent implementation
│   ├── ai_provider.py     # AI provider interface and Gemini implementation
│   ├── models.py          # Data models for session, messages, rounds
│   ├── consensus.py       # Consensus evaluation logic
│   ├── orchestrator.py    # Discussion orchestration
│   ├── persistence.py     # File persistence module
│   ├── notification.py    # ntfy.sh integration
│   └── main.py            # Application entry point
├── personas/
│   ├── manager.md
│   ├── agent_1.md
│   ├── agent_2.md
│   ├── agent_3.md
│   └── agent_4.md
├── topic.md
├── config.yaml
├── .env.example
├── .gitignore
├── requirements.txt
├── tests/
│   ├── test_config.py
│   ├── test_agent.py
│   ├── test_ai_provider.py
│   ├── test_consensus.py
│   ├── test_orchestrator.py
│   ├── test_persistence.py
│   ├── test_notification.py
│   ├── test_e2e.py
│   ├── test_complete.py
│   └── fixtures/
│       └── mock_responses.json
└── README.md
```

### Discussion workflow

1. **Initialize** — load config, topic, and personas; create a session.
2. **Manager Prep** — the Manager analyzes the topic and prepares a briefing.
3. **Independent Perspectives** — each subordinate agent evaluates the topic independently.
4. **Team Discussion** — the Manager moderates a controlled sequence of challenges, counterarguments, and summaries.
5. **Consensus Evaluation** — explicit criteria are checked after each round (agreement is never forced).
6. **Termination** — the maximum number of rounds is enforced; a qualified conclusion is produced if consensus is not reached.
## Prerequisites

- Python 3.10+
- A Google Gemini API key (see [API key configuration](#api-key-configuration))

## Installation

```bash
# Clone the repository
git clone git@github.com:DineshGehlot/BotTalk.git
cd BotTalk

# Create and activate a virtual environment (recommended)
python -m venv .venv
# Windows:
.venv\Scripts\Activate.ps1
# macOS/Linux:
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure your API key
cp .env.example .env
# Edit .env and set GEMINI_API_KEY
```

## API key configuration

BotTalk reads Gemini API key(s) from the environment variable(s) named in `config.ai.api_key_env` (default `GEMINI_API_KEYS`). The value can be a comma-separated list of environment variable names (for example `GEMINI_API_KEY_1,GEMINI_API_KEY_2`), or a single variable holding comma-separated keys (for example `GEMINI_API_KEYS=key1,key2,key3`).

When more than one key is configured, the provider uses them in priority order. If a key is exhausted (rate limit/quota) or rejected (auth error), the provider automatically moves to the next key. Rotation is transparent to the rest of the application; only when every key is unavailable does the run fail.

1. Copy `.env.example` to `.env`.
2. Set at least one key, for example:
   ```
   GEMINI_API_KEY_1=your-gemini-api-key-1-here
   GEMINI_API_KEY_2=your-gemini-api-key-2-here
   ```
   A single key can still use the legacy name `GEMINI_API_KEY`.
3. Never commit `.env` — it is listed in `.gitignore`.

## Model configuration

The AI provider and model(s) are configured in `config.yaml` under the `ai` section:

```yaml
ai:
  provider: "gemini"
  # Comma-separated model identifiers; the provider rotates to the next one
  # when the current model is exhausted or errors.
  models: "gemini-2.5-nano,gemini-2.5-flash,gemini-2.5-flash-lite"
  # Comma-separated env var names holding Gemini API keys.
  # When one key is exhausted the provider moves to the next.
  api_key_env: "GEMINI_API_KEYS"
  # Starting key index for rotation (0-based).
  current_key_index: 0
  # Seconds to wait between API requests to avoid rate limits.
  time_interval: 16
  temperature: 0.7
  max_output_tokens: 2048
  top_p: 0.9
  top_k: 40
```

When a model is exhausted (rate limit/quota), the provider moves to the next model in the list. No code changes are required.

## Persona customization

Each agent's behavior is defined in `personas/`:

- `personas/manager.md` — the moderator/briefing agent
- `personas/agent_1.md` — Optimist
- `personas/agent_2.md` — Skeptic
- `personas/agent_3.md` — Pragmatist
- `personas/agent_4.md` — Empath

Edit these files to adjust personalities, or add/remove agents and update `NUM_SUBORDINATES` in `src/main.py` accordingly.

## Topic customization

The discussion topic lives in `topic.md`. Edit it to set the subject, context, and goals for each run.

## ntfy.sh setup

ntfy.sh is used to broadcast the final conclusion. Configure it in `config.yaml` under `ntfy`:

```yaml
ntfy:
  enabled: true
  topic: "your-unique-channel-name"
  base_url: "https://ntfy.sh/"
```

Set `enabled: true` to publish notifications. Notifications are sent only once per session (no duplicates). If sending fails, the error is logged and the transcript is preserved.

## How to run

```bash
# From the repository root, with your virtual environment activated:
python -m src.main
```

On success you will see a terminal summary with the topic, number of rounds, consensus status, transcript path, and notification status. The full transcript is written to the `output/` directory as a Markdown file named with a timestamp, session ID, and topic slug.

## Output format

Each session produces a human-readable Markdown transcript in `output/` containing:

- Session ID, topic, creation timestamp, consensus status, total rounds
- The discussion topic
- The Manager briefing
- Each discussion round with speaker, role, and message
- Consensus evaluation per round (reached/not reached, criteria, dissenting agents)
- The final conclusion

## Consensus and termination

Consensus is evaluated after every round using explicit criteria:
- all expected agents contributed,
- the Manager provided a summary (when required),
- the heuristic agreement ratio meets the configured threshold,
- (optionally) unanimous agreement.

Agreement is never forced. If consensus is not reached before `max_rounds`, the discussion terminates with a qualified conclusion and `consensus_status` set to `not_reached`.

Every discussion terminates with an appropriate report.

## How to run tests

```bash
pytest
```

The suite mocks the AI provider so no real API calls are made. Coverage includes config loading/validation, persona/topic loading, agent responses, orchestration, round progression, consensus reached/not-reached, persistent dissent, API errors/malformed responses, transcript persistence, ntfy.sh success/failure, and end-to-end flows.

## Known limitations

- Consensus detection is heuristic (keyword-based) rather than semantic; tune `min_agreement_ratio` in `config.yaml` as needed.
- ntfy.sh notifications require network access and are disabled by default.
- A real Gemini API key is required for live runs; tests use mocks.

7. **Final Conclusion** — topic, summary, conclusion, arguments, counterarguments, agreements, disagreements, agent positions, consensus status, and rounds are recorded.
