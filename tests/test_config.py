"""Tests for configuration loading and validation."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from src.config import Config, load_config
from src.exceptions import ConfigurationError


def test_load_config_uses_defaults(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    config_path = tmp_path / "config.yaml"
    config_path.write_text("ai:\n  model: gemini-2.5-pro\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    config = load_config(str(config_path))
    assert config.ai.model == "gemini-2.5-pro"
    assert config.ai.provider == "gemini"
    assert config.discussion.max_rounds == 5
    assert config.ntfy.enabled is False


def test_get_api_key_raises_when_missing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GEMINI_API_KEYS", raising=False)
    config = Config()
    with pytest.raises(ConfigurationError):
        config.get_api_key()


def test_get_api_key_returns_env_value(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEYS", "test-key-123")
    config = Config()
    assert config.get_api_key() == "test-key-123"


def test_load_config_missing_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigurationError):
        load_config("does_not_exist.yaml")


def test_load_config_invalid_yaml(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    bad = tmp_path / "bad.yaml"
    bad.write_text("ai: [unclosed", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    with pytest.raises(ConfigurationError):
        load_config(str(bad))


def test_load_config_resolves_consensus_section(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    config_path = tmp_path / "config.yaml"
    config_path.write_text(
        "discussion:\n  max_rounds: 3\n  consensus:\n    min_agreement_ratio: 0.8\n    require_unanimous: true\n",
        encoding="utf-8",
    )
    monkeypatch.chdir(tmp_path)
    config = load_config(str(config_path))
    assert config.discussion.max_rounds == 3
    assert config.discussion.consensus.min_agreement_ratio == 0.8
    assert config.discussion.consensus.require_unanimous is True


def test_ntfy_url_property():
    config = Config()
    assert config.ntfy.url == "https://ntfy.sh/botalk-discussion"


def test_get_api_keys_returns_multiple(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("GEMINI_API_KEY_1", "key-one")
    monkeypatch.setenv("GEMINI_API_KEY_2", "key-two")
    config = Config()
    config.ai.api_key_env = "GEMINI_API_KEY_1,GEMINI_API_KEY_2"
    assert config.get_api_keys() == ["key-one", "key-two"]
    assert config.get_api_key() == "key-one"


def test_get_api_keys_raises_when_all_missing(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("GEMINI_API_KEY_1", raising=False)
    monkeypatch.delenv("GEMINI_API_KEY_2", raising=False)
    config = Config()
    config.ai.api_key_env = "GEMINI_API_KEY_1,GEMINI_API_KEY_2"
    with pytest.raises(ConfigurationError):
        config.get_api_keys()


def test_api_key_envs_splits_comma_separated():
    config = Config()
    config.ai.api_key_env = "KEY_A, KEY_B"
    assert config.ai.api_key_envs == ["KEY_A", "KEY_B"]
