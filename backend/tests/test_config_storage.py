"""Tests for production STORAGE_MODE=memory startup warning in app.config."""

from __future__ import annotations

import logging

import pytest

from app.config import clear_config_cache, get_config


@pytest.fixture(autouse=True)
def _isolate_config_cache() -> None:
    clear_config_cache()
    yield
    clear_config_cache()


def test_warns_once_for_production_memory_and_default(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("STORAGE_MODE", "memory")

    with caplog.at_level(logging.WARNING, logger="app.config"):
        cfg1 = get_config()
        cfg2 = get_config()

    assert cfg1 is cfg2
    app_warnings = [
        r for r in caplog.records if r.name == "app.config" and r.levelno == logging.WARNING
    ]
    assert len(app_warnings) == 1
    msg = app_warnings[0].getMessage()
    assert "production" in msg
    assert "memory" in msg
    assert "--max-instances=1" in msg


def test_warns_for_production_when_storage_mode_unset(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.delenv("STORAGE_MODE", raising=False)

    with caplog.at_level(logging.WARNING, logger="app.config"):
        cfg = get_config()

    assert cfg.storage_mode == "memory"
    assert any(r.name == "app.config" and r.levelno == logging.WARNING for r in caplog.records)


@pytest.mark.parametrize("env", ["development", "staging"])
def test_no_warning_for_non_production_memory(
    env: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("APP_ENV", env)
    monkeypatch.setenv("STORAGE_MODE", "memory")

    with caplog.at_level(logging.WARNING, logger="app.config"):
        get_config()

    assert not [r for r in caplog.records if r.name == "app.config"]


@pytest.mark.parametrize("mode", ["local", "gcp", "firestore_gcs"])
def test_no_warning_for_production_non_memory_mode(
    mode: str,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("STORAGE_MODE", mode)

    with caplog.at_level(logging.WARNING, logger="app.config"):
        get_config()

    assert not [r for r in caplog.records if r.name == "app.config"]


def test_warning_contains_no_secret_values(
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    fake_session_secret = "super-secret-session-value-xyz"
    fake_gemini_key = "super-secret-gemini-key-xyz"
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("STORAGE_MODE", "memory")
    monkeypatch.setenv("SESSION_SECRET", fake_session_secret)
    monkeypatch.setenv("GEMINI_API_KEY", fake_gemini_key)

    with caplog.at_level(logging.WARNING, logger="app.config"):
        get_config()

    assert any(r.name == "app.config" and r.levelno == logging.WARNING for r in caplog.records)
    assert fake_session_secret not in caplog.text
    assert fake_gemini_key not in caplog.text
