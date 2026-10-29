"""Tests for the AI provider."""

from __future__ import annotations

import pytest

from src.ai_provider import AIProviderError, GeminiProvider, GenerationResult


def test_generate_returns_content(mocker):
    mock_client = mocker.MagicMock()
    mock_response = mocker.MagicMock()
    mock_response.text = "Hello from Gemini"
    mock_client.models.generate_content.return_value = mock_response
    mocker.patch("src.ai_provider.genai.Client", return_value=mock_client)

    provider = GeminiProvider(api_key="key", model="gemini-2.5-pro")
    result = provider.generate("prompt")
    assert result.content == "Hello from Gemini"
    assert result.model == "gemini-2.5-pro"
    mock_client.models.generate_content.assert_called_once()


def test_generate_empty_response_raises(mocker):
    mock_client = mocker.MagicMock()
    mock_response = mocker.MagicMock()
    mock_response.text = ""
    mock_client.models.generate_content.return_value = mock_response
    mocker.patch("src.ai_provider.genai.Client", return_value=mock_client)

    provider = GeminiProvider(api_key="key", model="gemini-2.5-pro")
    with pytest.raises(AIProviderError):
        provider.generate("prompt")


def test_generate_rate_limit_raises(mocker):
    mock_client = mocker.MagicMock()
    mock_client.models.generate_content.side_effect = Exception("429 quota exceeded")
    mocker.patch("src.ai_provider.genai.Client", return_value=mock_client)

    provider = GeminiProvider(api_key="key", model="gemini-2.5-pro")
    with pytest.raises(AIProviderError) as excinfo:
        provider.generate("prompt")
    assert "rate limit" in str(excinfo.value).lower()


def test_generate_auth_error_raises(mocker):
    mock_client = mocker.MagicMock()
    mock_client.models.generate_content.side_effect = Exception("401 API key invalid")
    mocker.patch("src.ai_provider.genai.Client", return_value=mock_client)

    provider = GeminiProvider(api_key="key", model="gemini-2.5-pro")
    with pytest.raises(AIProviderError) as excinfo:
        provider.generate("prompt")
    assert "authentication" in str(excinfo.value).lower()


def test_single_key_backward_compat(mocker):
    """Existing single-key construction still works."""
    mock_client = mocker.MagicMock()
    mock_response = mocker.MagicMock()
    mock_response.text = "Hello from Gemini"
    mock_client.models.generate_content.return_value = mock_response
    mocker.patch("src.ai_provider.genai.Client", return_value=mock_client)

    provider = GeminiProvider(api_key="key", model="gemini-2.5-pro")
    result = provider.generate("prompt")
    assert result.content == "Hello from Gemini"
    assert result.model == "gemini-2.5-pro"


def _client_factory(mocker, behaviors):
    """Return a side_effect that builds a mock client per API key.

    ``behaviors`` maps api_key -> dict with either ``side_effect`` (Exception to
    raise) or ``text`` (successful response content).
    """

    def factory(api_key):
        client = mocker.MagicMock()
        spec = behaviors.get(api_key, {})
        if "side_effect" in spec:
            client.models.generate_content.side_effect = spec["side_effect"]
        else:
            resp = mocker.MagicMock()
            resp.text = spec.get("text", "")
            client.models.generate_content.return_value = resp
        return client

    return factory


def test_rotation_moves_to_next_key_on_rate_limit(mocker):
    """When the first key is rate-limited, the provider moves to the next key."""
    mocker.patch(
        "src.ai_provider.genai.Client",
        side_effect=_client_factory(
            mocker,
            {
                "key-1": {"side_effect": Exception("429 quota exceeded")},
                "key-2": {"text": "ok from key 2"},
            },
        ),
    )

    provider = GeminiProvider(api_keys=["key-1", "key-2"], model="gemini-2.5-pro")
    result = provider.generate("prompt")
    assert result.content == "ok from key 2"
    # Both keys were attempted; only the first is exhausted.
    assert provider._exhausted == {0}


def test_rotation_moves_to_next_key_on_auth_error(mocker):
    """When the first key fails auth, the provider moves to the next key."""
    mocker.patch(
        "src.ai_provider.genai.Client",
        side_effect=_client_factory(
            mocker,
            {
                "key-1": {"side_effect": Exception("401 API key invalid")},
                "key-2": {"text": "ok from key 2"},
            },
        ),
    )

    provider = GeminiProvider(api_keys=["key-1", "key-2"], model="gemini-2.5-pro")
    result = provider.generate("prompt")
    assert result.content == "ok from key 2"


def test_all_keys_exhausted_raises(mocker):
    """When every key is rate-limited, the last error is raised."""
    mocker.patch(
        "src.ai_provider.genai.Client",
        side_effect=_client_factory(
            mocker,
            {
                "key-1": {"side_effect": Exception("429 quota exceeded")},
                "key-2": {"side_effect": Exception("429 quota exceeded")},
            },
        ),
    )

    provider = GeminiProvider(api_keys=["key-1", "key-2"], model="gemini-2.5-pro")
    with pytest.raises(AIProviderError) as excinfo:
        provider.generate("prompt")
    assert "rate limit" in str(excinfo.value).lower()
    assert provider._exhausted == {0, 1}


def test_no_keys_raises():
    provider = GeminiProvider(model="gemini-2.5-pro")
    with pytest.raises(AIProviderError):
        provider.generate("prompt")