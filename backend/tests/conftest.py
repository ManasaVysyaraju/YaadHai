"""Tests never reach the real Sarvam: Prism is "down" unless a test replaces it."""

import pytest

from app import sarvam


@pytest.fixture(autouse=True)
def prism_down(monkeypatch):
    def down(state, questions):
        raise sarvam.SarvamError("Prism is off in tests.")

    monkeypatch.setattr(sarvam, "decide", down)
