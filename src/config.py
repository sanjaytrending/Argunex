"""Configuration loading and validation for BotTalk."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

import yaml
from dotenv import load_dotenv

from .exceptions import ConfigurationError


@dataclass
class AIConfig:
    provider: str = "gemini"
    model: str = "gemini-2.5-flash"
    # Comma-separated list of model identifiers. The provider rotates to the
    # next model when the current model is exhausted or returns an error.
    models: str = "gemini-2.5-nano,gemini-2.5-flash,gemini-2.5-flash-lite"
    # Comma-separated env var names OR a single env var holding comma-separated keys.
    api_key_env: str = "GEMINI_API_KEYS"
    current_key_index: int = 0
    time_interval: float = 0.0
    temperature: float = 0.7
    max_output_tokens: int = 2048
    top_p: float = 0.9
    top_k: int = 40

    @property
    def api_key_envs(self) -> List[str]:
        """Return the ordered list of environment variable names to read keys from."""
        return [name.strip() for name in self.api_key_env.split(",") if name.strip()]

    def _parse_keys_from_env(self, name: str) -> List[str]:
        """Parse keys from an env var. Supports comma-separated keys in one var."""
        raw = os.environ.get(name, "")
        if not raw:
            return []
        return [k.strip() for k in raw.split(",") if k.strip()]

    @property
    def api_key(self) -> Optional[str]:
        """Return the first available API key (backward-compatible accessor)."""
        keys = self.api_keys
        return keys[0] if keys else None

    @property
    def api_keys(self) -> List[str]:
        """Return all available API keys found in the environment, in priority order.

        Reads from each var in ``api_key_envs``. A single var may contain
        comma-separated keys (e.g. GEMINI_API_KEYS="key1,key2,key3").
        """
        keys: List[str] = []
        seen: set = set()
        for name in self.api_key_envs:
            for key in self._parse_keys_from_env(name):
                if key and key not in seen:
                    keys.append(key)
                    seen.add(key)
        return keys

    def get_api_keys(self) -> List[str]:
        """Return all configured API keys, raising if none are available."""
        keys = self.api_keys
        if not keys:
            names = ", ".join(self.api_key_envs) or self.api_key_env
            raise ConfigurationError(
                f"No API key found in environment variable(s) '{names}'. "
                "Set them in a .env file or your environment (see .env.example)."
            )
        return keys

    @property
    def model_list(self) -> List[str]:
        """Return the ordered list of model identifiers from the ``models`` config."""
        raw = self.__dataclass_fields__["models"].default
        return [m.strip() for m in raw.split(",") if m.strip()]

    def get_next_model(self, current: str) -> Optional[str]:
        """Return the next model in the rotation after ``current``.

        Rotates cyclically so the list is used round-robin across API quota
        limits / key rotations.
        """
        available = self.model_list
        if not available:
            return None
        if current not in available:
            return available[0]
        idx = (available.index(current) + 1) % len(available)
        return available[idx]

    def get_api_key(self) -> str:
        """Return the first configured API key (backward-compatible accessor)."""
        return self.get_api_keys()[0]

    def get_rotated_keys(self) -> List[str]:
        """Return keys rotated so ``current_key_index`` is first."""
        keys = self.get_api_keys()
        if not keys:
            return keys
        idx = self.current_key_index % len(keys)
        return keys[idx:] + keys[:idx]


@dataclass
class ConsensusConfig:
    min_agreement_ratio: float = 0.6
    require_unanimous: bool = False
    require_manager_approval: bool = True


@dataclass
class DiscussionConfig:
    max_rounds: int = 5
    consensus: ConsensusConfig = field(default_factory=ConsensusConfig)


@dataclass
class NtfyConfig:
    enabled: bool = False
    topic: str = "botalk-discussion"
    base_url: str = "https://ntfy.sh/"

    @property
    def url(self) -> str:
        return f"{self.base_url.rstrip('/')}/{self.topic}"


@dataclass
class OutputConfig:
    directory: str = "output"


@dataclass
class Config:
    ai: AIConfig = field(default_factory=AIConfig)
    discussion: DiscussionConfig = field(default_factory=DiscussionConfig)
    ntfy: NtfyConfig = field(default_factory=NtfyConfig)
    output: OutputConfig = field(default_factory=OutputConfig)

    def get_api_key(self) -> str:
        """Return the first configured API key (backward-compatible accessor)."""
        return self.ai.get_api_key()

    def get_api_keys(self) -> List[str]:
        """Return all configured API keys, raising if none are available."""
        return self.ai.get_api_keys()


def load_config(path: str = "config.yaml") -> Config:
    """Load configuration from a YAML file, resolving secrets from environment variables."""
    load_dotenv(override=False)

    if not os.path.exists(path):
        raise ConfigurationError(f"Configuration file not found: {path}")

    try:
        with open(path, "r", encoding="utf-8") as handle:
            raw = yaml.safe_load(handle) or {}
    except yaml.YAMLError as exc:
        raise ConfigurationError(f"Invalid YAML in configuration file {path}: {exc}") from exc

    if not isinstance(raw, dict):
        raise ConfigurationError("Configuration file must contain a YAML mapping at the top level.")

    return _build_config(raw)


def _build_config(raw: Dict[str, Any]) -> Config:
    ai_raw = raw.get("ai", {}) or {}
    discussion_raw = raw.get("discussion", {}) or {}
    ntfy_raw = raw.get("ntfy", {}) or {}
    output_raw = raw.get("output", {}) or {}
    consensus_raw = discussion_raw.get("consensus", {}) or {}

    return Config(
        ai=AIConfig(
            provider=str(ai_raw.get("provider", "gemini")),
            model=str(ai_raw.get("model", "gemini-2.5-flash")),
            api_key_env=str(ai_raw.get("api_key_env", "GEMINI_API_KEYS")),
            current_key_index=int(ai_raw.get("current_key_index", 0)),
            time_interval=float(ai_raw.get("time_interval", 0.0)),
            temperature=float(ai_raw.get("temperature", 0.7)),
            max_output_tokens=int(ai_raw.get("max_output_tokens", 2048)),
            top_p=float(ai_raw.get("top_p", 0.9)),
            top_k=int(ai_raw.get("top_k", 40)),
        ),
        discussion=DiscussionConfig(
            max_rounds=int(discussion_raw.get("max_rounds", 5)),
            consensus=ConsensusConfig(
                min_agreement_ratio=float(consensus_raw.get("min_agreement_ratio", 0.6)),
                require_unanimous=bool(consensus_raw.get("require_unanimous", False)),
                require_manager_approval=bool(consensus_raw.get("require_manager_approval", True)),
            ),
        ),
        ntfy=NtfyConfig(
            enabled=bool(ntfy_raw.get("enabled", False)),
            topic=str(ntfy_raw.get("topic", "botalk-discussion")),
            base_url=str(ntfy_raw.get("base_url", "https://ntfy.sh/")),
        ),
        output=OutputConfig(
            directory=str(output_raw.get("directory", "output")),
        ),
    )