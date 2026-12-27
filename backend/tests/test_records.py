"""Records: times, summaries and older databases. All names are invented."""

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app import records, sarvam

PAPA = {"name": "Papa", "relation": "", "phone": "+91 90000 00001",
        "call_gap_days": 3, "allowed_days": [0, 1, 2, 3, 4, 5, 6]}


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def papa(client):
    return client.post("/api/people", json=PAPA).json()["id"]


def _cards(pid, *texts):
    return [{"person_id": pid, "text": t, "type": "funny"} for t in texts]


def test_cards_from_one_recording_share_its_time_and_summary(client, papa):
    at = datetime.now(timezone.utc) - timedelta(minutes=10)
    r = client.post("/api/moments/approve", json={
        "cards": _cards(papa, "Burnt the dosa", "Sang a song"), "source": "call",
        "recorded_at": at.isoformat(), "summary": " Papa burnt the dosa and sang. "})
    assert r.status_code == 201
    first, second = client.get("/api/moments").json()
    assert first["record"] == second["record"]
    assert first["record"]["kind"] == "call"
    assert first["record"]["summary"] == "Papa burnt the dosa and sang."
    assert datetime.fromisoformat(first["record"]["created_at"]) == at.replace(microsecond=0)


@pytest.mark.parametrize("when", ["2020-01-01T10:00:00Z", "2099-01-01T10:00:00Z", "2026-12-27T10:00:00", None])
def test_a_wrong_time_becomes_now(client, papa, when):
    client.post("/api/moments/approve", json={"cards": _cards(papa, "Sang"), "source": "voice_note", "recorded_at": when})
    saved = datetime.fromisoformat(client.get("/api/moments").json()[0]["record"]["created_at"])
    assert abs(datetime.now(timezone.utc) - saved) < timedelta(minutes=1)


def test_a_typed_moment_has_a_time_and_no_summary(client, papa):
    client.post(f"/api/people/{papa}/moments", json={"text": "Sang", "type": "sweet"})
    record = client.get("/api/moments").json()[0]["record"]
    assert (record["kind"], record["summary"]) == ("typed", None)


def test_summary_sees_only_the_kept_cards_and_saves_nothing(client, papa, monkeypatch):
    seen = []
    monkeypatch.setattr(sarvam, "chat", lambda messages, **_kw: seen.append(messages[-1]["content"]) or '"Papa sang."')
    r = client.post("/api/notes/summary", json={"cards": _cards(papa, "Sang a song")})
    assert r.json() == {"summary": "Papa sang."}
    assert seen == ["Moments:\n- About Papa: Sang a song"]
    assert client.get("/api/moments").json() == []


def test_an_invented_summary_is_replaced_by_the_moments(monkeypatch):
    monkeypatch.setattr(sarvam, "chat", lambda messages, **_kw: "Papa won a prize.")
    monkeypatch.setattr(sarvam, "decide", lambda state, questions: {"invented": 0.9})
    assert records.summarize([("Papa", "Sang"), ("Nani", "Cooked")]) == "Papa: Sang · Nani: Cooked"


def test_a_failed_summary_is_a_clear_error(client, papa, monkeypatch):
    def down(messages, **_kw):
        raise sarvam.SarvamError("Sarvam is busy right now.")

    monkeypatch.setattr(sarvam, "chat", down)
    r = client.post("/api/notes/summary", json={"cards": _cards(papa, "Sang")})
    assert r.status_code == 502 and "busy" in r.json()["detail"]


def test_someone_elses_person_cannot_be_summarised(app, papa):
    with TestClient(app) as stranger:
        assert stranger.post("/api/notes/summary", json={"cards": _cards(papa, "x")}).status_code == 404


def test_an_older_database_keeps_its_moments(client, papa, app, tmp_path):
    client.post(f"/api/people/{papa}/moments", json={"text": "Old one", "type": "sweet"})
    with sqlite3.connect(tmp_path / "test.db") as conn:
        conn.execute("CREATE TABLE m2 AS SELECT id, person_id, text, type, event_date, approved, last_used FROM moments")
        conn.execute("DROP TABLE moments")
        conn.execute("ALTER TABLE m2 RENAME TO moments")
    conn.close()
    from app.db import init_db

    init_db()
    init_db()  # a second start changes nothing
    [old] = client.get("/api/moments").json()
    assert (old["text"], old["record"]) == ("Old one", None)
