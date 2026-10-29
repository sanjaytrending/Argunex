"""ntfy.sh broadcast notification."""

from __future__ import annotations

import re

import httpx

from .exceptions import NotificationError


def _sanitize_header_value(value: str) -> str:
    """Remove newlines and control characters from an HTTP header value."""
    return re.sub(r"[\r\n\t\x00-\x1f\x7f]+", " ", value).strip()


class NotificationManager:
    """Publishes final conclusions to an ntfy.sh topic."""

    def __init__(self, enabled: bool, topic: str, base_url: str = "https://ntfy.sh/"):
        self.enabled = enabled
        self.topic = topic
        self.base_url = base_url.rstrip("/")
        self.url = f"{self.base_url}/{self.topic}"
        self._sent = False

    def send(self, title: str, message: str) -> bool:
        """Send a notification. Returns True when sent, False when disabled/duplicate."""
        if not self.enabled:
            return False
        if self._sent:
            return False
        try:
            with httpx.Client(timeout=10.0) as client:
                response = client.post(
                    self.url,
                    content=message.encode("utf-8"),
                    headers={
                        "Title": _sanitize_header_value(title),
                    },
                )
                response.raise_for_status()
        except Exception as exc:  # noqa: BLE001 - network/HTTP errors are logged by the caller
            raise NotificationError(f"Failed to send ntfy.sh notification: {exc}") from exc
        self._sent = True
        return True