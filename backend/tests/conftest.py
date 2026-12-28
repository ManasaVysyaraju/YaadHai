"""Tests never reach the real Sarvam or the live database: it is "down" unless a test replaces it."""

import pytest

from app import sarvam


@pytest.fixture(autouse=True)
def no_live_database(monkeypatch):
    # .env may hold the real keys. Empty values win over it, even if it is read again.
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("AUTH_TOKEN", "")


@pytest.fixture(autouse=True)
def prism_down(monkeypatch):
    def down(*_args, **_kw):
        raise sarvam.SarvamError("Sarvam is off in tests.")

    monkeypatch.setattr(sarvam, "decide", down)
    monkeypatch.setattr(sarvam, "chat", down)
