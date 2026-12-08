"""check_app success/retry/failure behavior — request_app_check mocked."""

from unittest.mock import MagicMock

import requests

from nomix_clicker import AppCheck, Clicker, check_app
from nomix_clicker import recognition as rec

PAYLOAD = {"matches": True, "detected_app_name": "Instagram", "latency": 0.2}


def test_check_app_success(monkeypatch):
    monkeypatch.setattr(rec, "request_app_check", MagicMock(return_value=PAYLOAD))
    result = check_app("dev", "Instagram")
    assert isinstance(result, AppCheck)
    assert result.matches is True
    assert result.detected_app_name == "Instagram"


def test_check_app_accepts_clicker(monkeypatch):
    mock = MagicMock(return_value=PAYLOAD)
    monkeypatch.setattr(rec, "request_app_check", mock)
    check_app(Clicker("dev-77"), "Instagram")
    mock.assert_called_once_with("dev-77", "Instagram")


def test_check_app_retries_then_succeeds(monkeypatch):
    mock = MagicMock(side_effect=[requests.RequestException("boom"), PAYLOAD])
    monkeypatch.setattr(rec, "request_app_check", mock)
    result = check_app("dev", "Instagram", retries=3, retry_delay=0)
    assert result is not None
    assert mock.call_count == 2


def test_check_app_returns_none_after_all_retries(monkeypatch):
    mock = MagicMock(side_effect=requests.RequestException("down"))
    monkeypatch.setattr(rec, "request_app_check", mock)
    assert check_app("dev", "Instagram", retries=2, retry_delay=0) is None
    assert mock.call_count == 2


def test_check_app_does_not_retry_auth_errors(monkeypatch):
    err = requests.HTTPError("401 Client Error")
    err.response = MagicMock(status_code=401)
    mock = MagicMock(side_effect=err)
    monkeypatch.setattr(rec, "request_app_check", mock)
    assert check_app("dev", "Instagram", retries=3, retry_delay=0) is None
    assert mock.call_count == 1
