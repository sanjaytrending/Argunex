"""Tests for notifications."""

from __future__ import annotations

import pytest

from src.exceptions import NotificationError
from src.notification import NotificationManager


def test_notification_disabled_returns_false():
    nm = NotificationManager(enabled=False, topic="x")
    assert nm.send("title", "body") is False


def test_notification_no_duplicates(mocker):
    mock_client = mocker.MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_response = mocker.MagicMock()
    mock_response.status_code = 200
    mock_client.post.return_value = mock_response
    mocker.patch("src.notification.httpx.Client", return_value=mock_client)

    nm = NotificationManager(enabled=True, topic="botalk-discussion")
    assert nm.send("title", "body") is True
    assert nm.send("title", "body") is False  # no duplicate within a session


def test_notification_failure_raises(mocker):
    mock_client = mocker.MagicMock()
    mock_client.__enter__.return_value = mock_client
    mock_client.post.side_effect = Exception("network down")
    mocker.patch("src.notification.httpx.Client", return_value=mock_client)

    nm = NotificationManager(enabled=True, topic="x")
    with pytest.raises(NotificationError):
        nm.send("title", "body")