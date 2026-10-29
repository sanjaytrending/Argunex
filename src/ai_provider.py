"""AI provider interface and Gemini implementation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import List, Optional
import time

from google import genai
from google.genai import types as genai_types

from .exceptions import AIProviderError, ModelExhaustedError


@dataclass
class GenerationResult:
    """Result of a text generation request."""

    content: str
    model: str
    finish_reason: Optional[str] = None
    usage: Optional[dict] = None


class AIProvider(ABC):
    """Abstract interface for AI text-generation providers."""

    @abstractmethod
    def generate(self, prompt: str, system_instruction: Optional[str] = None) -> GenerationResult:
        """Generate text for a given prompt."""
        raise NotImplementedError

    @property
    @abstractmethod
    def model_name(self) -> str:
        """Return the model identifier used by this provider."""
        raise NotImplementedError


class GeminiProvider(AIProvider):
    """Google Gemini implementation of AIProvider with automatic API-key and model rotation.

    When more than one API key is supplied, the provider tries them in order.
    If a key is exhausted (rate limit / quota) or invalid (auth error), it is
    marked exhausted and the next key is used.

    When a model (not key) fails, the provider rotates to the next model in
    the configured ``models`` list. When all models are exhausted, a
    :class:`ModelExhaustedError` is raised.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        api_keys: Optional[List[str]] = None,
        model: str = "gemini-2.5-flash",
        temperature: float = 0.7,
        max_output_tokens: int = 2048,
        top_p: float = 0.9,
        top_k: int = 40,
        time_interval: float = 0.0,
        current_key_index: int = 0,
        config: Optional['Config'] = None,
    ):
        if api_keys is not None:
            keys = [k for k in api_keys if k]
        elif api_key is not None:
            keys = [api_key]
        else:
            keys = []
        self._keys: List[str] = keys
        self._clients = {i: genai.Client(api_key=k) for i, k in enumerate(keys)}
        self._model = model
        self._temperature = temperature
        self._max_output_tokens = max_output_tokens
        self._top_p = top_p
        self._top_k = top_k
        self._time_interval = time_interval
        # Rotate keys so current_key_index is first.
        if keys:
            idx = current_key_index % len(keys)
            self._keys = keys[idx:] + keys[:idx]
            self._clients = {i: genai.Client(api_key=k) for i, k in enumerate(self._keys)}
        self._index = 0
        # Keys that have returned a rate-limit/auth error and should be skipped.
        self._exhausted: set[int] = set()
        self._config = config

    @property
    def models(self) -> List[str]:
        """Return the ordered list of model identifiers to rotate through."""
        if self._config is not None and hasattr(self._config, "ai") and hasattr(self._config.ai, "model_list"):
            return self._config.ai.model_list
        return [self._model]

    def _next_available_index(self) -> Optional[int]:
        """Return the index of the next non-exhausted key, advancing the cursor."""
        n = len(self._keys)
        for _ in range(n):
            if self._index not in self._exhausted:
                return self._index

    def _translate_error(self, exc: Exception, message: str, low: str) -> AIProviderError:
        if "quota" in low or "rate" in low or "429" in message:
            return AIProviderError(f"AI provider rate limit exceeded: {message}")
        if "deadline" in low or "timeout" in low:
            return AIProviderError(f"AI provider request timed out: {message}")
        if "api key" in low or "authentication" in low or "401" in message or "403" in message:
            return AIProviderError(f"AI provider authentication failed: {message}")
        return AIProviderError(f"AI provider error: {message}")

        return None



    def model_name(self) -> str:
        """Return the model identifier used by this provider."""
        return self._model

    def generate(self, prompt: str, system_instruction: Optional[str] = None) -> GenerationResult:
        """Generate text for a given prompt, rotating models when exhausted.

        When one model hits a rate limit / quota error, the provider moves to
        the next model in the rotation and continues. When all models are
        exhausted, a :class:`ModelExhaustedError` is raised.
        """
        # Determine the initial model. Prefer the provider-level model, but
        # fall back to a legacy single-model name when config provides a list.
        configured_model = self._model

        config = genai_types.GenerateContentConfig(
            temperature=self._temperature,
            max_output_tokens=self._max_output_tokens,
            top_p=self._top_p,
            top_k=self._top_k,
        )
        if system_instruction:
            config.system_instruction = system_instruction

        max_transient_retries = 2
        last_retryable_error: Optional[AIProviderError] = None

        for model in self.models:
            # Try all non-exhausted keys for this model
            for idx in range(len(self._keys)):
                if idx in self._exhausted:
                    continue
                client = self._clients[idx]
                if self._time_interval > 0:
                    time.sleep(self._time_interval)

                transient_retries = 0
                while True:
                    try:
                        response = client.models.generate_content(
                            model=model,
                            contents=prompt,
                            config=config,
                        )

                        content = getattr(response, "text", None) or ""
                        if not content.strip():
                            raise AIProviderError("Model returned an empty response.")

                        return GenerationResult(
                            content=content.strip(),
                            model=model,
                            finish_reason=getattr(response, "finish_reason", None),
                        )
                    except AIProviderError:
                        raise
                    except Exception as exc:  # noqa: BLE001
                        message = str(exc)
                        low = message.lower()
                        retryable = (
                            "quota" in low
                            or "rate" in low
                            or "429" in message
                            or "503" in message
                            or "unavailable" in low
                            or "api key" in low
                            or "authentication" in low
                            or "401" in message
                            or "403" in message
                        )
                        translated = self._translate_error(exc, message, low)

                        if "503" in message or "unavailable" in low:
                            transient_retries += 1
                            if transient_retries <= max_transient_retries:
                                wait = self._time_interval + (5 * transient_retries)
                                time.sleep(wait)
                                continue
                            # Exhausted retries on this key; fall through to next key.

                        if retryable:
                            last_retryable_error = translated
                            self._exhausted.add(idx)
                            # Try next key for the same model.
                            break
                        raise translated

            # All keys for this model were exhausted. Move to the next model
            # in rotation, or exit if this was the last model.
            if self._config is not None:
                configured_model = self._config.get_next_model(model)
                if configured_model is None:
                    break
            else:
                break

        if last_retryable_error is not None:
            raise last_retryable_error
        raise ModelExhaustedError("All configured models are exhausted or unavailable.")

        if last_retryable_error is not None:
            raise last_retryable_error
        raise ModelExhaustedError("All configured models are exhausted or unavailable.")


