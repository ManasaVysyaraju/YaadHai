"""Voice note, call upload and approve endpoints, with Sarvam replaced by fakes.

Checks that audio is deleted after transcription even when a later step fails,
that call uploads need consent, and that everything stays in its own session.
"""

import os

import pytest
from fastapi.testclient import TestClient

from app import notes_api, sarvam

PAPA = {"name": "Papa", "relation": "Father", "phone": "+91 90000 00001",
        "call_gap_days": 3, "allowed_days": [0, 1, 2, 3, 4, 5, 6]}
CARD = {"person": "Papa", "text": "Burnt the dosa", "type": "funny", "when": None,
        "tense": "past", "quote": "dosa jala diya"}


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    # Run call jobs inline so tests do not wait on threads.
    monkeypatch.setattr(notes_api, "_start_thread", lambda target, *args: target(*args))
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def seen_paths():
    return []


@pytest.fixture()
def fake_sarvam(monkeypatch, seen_paths):
    import json

    def transcribe_note(path, content_type, keyterms=()):
        assert os.path.exists(path)
        seen_paths.append(path)
        return "Papa ne phir dosa jala diya"

    def transcribe_call(path, keyterms=()):
        assert os.path.exists(path)
        seen_paths.append(path)
        return "Speaker 1: Kya hua?\nSpeaker 2: Papa ne phir dosa jala diya"

    monkeypatch.setattr(sarvam, "transcribe_note", transcribe_note)
    monkeypatch.setattr(sarvam, "transcribe_call", transcribe_call)
    monkeypatch.setattr(sarvam, "chat", lambda messages: json.dumps({"moments": [CARD]}))


def _papa(client):
    return client.post("/api/people", json=PAPA).json()["id"]


def _note(client, pid=None, content_type="audio/webm"):
    data = {"today": "2026-12-26"}
    if pid:
        data["person_id"] = str(pid)
    return client.post("/api/notes/voice", data=data,
                       files={"audio": ("note.webm", b"fake-audio-bytes", content_type)})


# ---------- voice note ----------

def test_voice_note_returns_cards_and_deletes_audio(client, fake_sarvam, seen_paths):
    pid = _papa(client)
    r = _note(client, pid)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["transcript"] == "Papa ne phir dosa jala diya"
    assert body["cards"][0]["person_id"] == pid
    assert body["cards"][0]["type"] == "funny"
    assert seen_paths and not os.path.exists(seen_paths[0])
    # Nothing is saved before approval.
    assert client.get(f"/api/people/{pid}").json()["moments"] == []


def test_audio_deleted_even_when_finding_moments_fails(client, fake_sarvam, seen_paths, monkeypatch):
    def broken_chat(messages):
        raise sarvam.SarvamError("Sarvam is busy right now.")

    monkeypatch.setattr(sarvam, "chat", broken_chat)
    r = _note(client, _papa(client))
    assert r.status_code == 502
    assert r.json()["detail"] == "Sarvam is busy right now."
    assert not os.path.exists(seen_paths[0])


def test_audio_deleted_when_transcription_fails(client, monkeypatch, seen_paths):
    def broken(path, content_type, keyterms=()):
        seen_paths.append(path)
        raise sarvam.SarvamError("Sarvam refused the API key.")

    monkeypatch.setattr(sarvam, "transcribe_note", broken)
    r = _note(client)
    assert r.status_code == 502
    assert not os.path.exists(seen_paths[0])


def test_people_names_are_sent_as_key_terms(client, monkeypatch, fake_sarvam):
    seen = {}

    def transcribe_note(path, content_type, keyterms=()):
        seen["terms"] = list(keyterms)
        return "Papa ne phir dosa jala diya"

    monkeypatch.setattr(sarvam, "transcribe_note", transcribe_note)
    _note(client, _papa(client))
    assert seen["terms"] == ["Papa", "Father"]


def test_unknown_audio_format_is_refused(client, fake_sarvam):
    assert _note(client, content_type="video/x-msvideo").status_code == 415


def test_empty_note_is_refused(client, fake_sarvam):
    r = client.post("/api/notes/voice", files={"audio": ("note.webm", b"", "audio/webm")})
    assert r.status_code == 400


def test_voice_note_for_someone_elses_person(app, fake_sarvam):
    with TestClient(app) as meera, TestClient(app) as stranger:
        pid = _papa(meera)
        assert _note(stranger, pid).status_code == 404


# ---------- call upload ----------

def _call(client, consent=True, name="call.m4a", pid=None):
    data = {"consent": "true" if consent else "false", "today": "2026-12-26"}
    if pid:
        data["person_id"] = str(pid)
    return client.post("/api/notes/call", data=data,
                       files={"audio": (name, b"fake-call-audio", "audio/mp4")})


def test_call_upload_needs_consent(client, fake_sarvam):
    r = _call(client, consent=False)
    assert r.status_code == 400
    assert "agreed" in r.json()["detail"]


def test_call_upload_refuses_non_audio(client, fake_sarvam):
    assert _call(client, name="notes.pdf").status_code == 415


def test_call_upload_gives_cards_once_and_deletes_audio(client, fake_sarvam, seen_paths):
    pid = _papa(client)
    r = _call(client, pid=pid)
    assert r.status_code == 202
    job_id = r.json()["job_id"]

    status = client.get(f"/api/notes/call/{job_id}").json()
    assert status["state"] == "done"
    assert status["cards"][0]["text"] == "dosa jala diya"
    assert not os.path.exists(seen_paths[0])
    # Cards are handed over once and not kept on the server.
    assert client.get(f"/api/notes/call/{job_id}").status_code == 404


def test_call_upload_failure_is_reported_and_audio_deleted(client, monkeypatch, seen_paths):
    def broken(path, keyterms=()):
        seen_paths.append(path)
        raise sarvam.SarvamError("The recording took too long to process.")

    monkeypatch.setattr(sarvam, "transcribe_call", broken)
    job_id = _call(client).json()["job_id"]
    status = client.get(f"/api/notes/call/{job_id}").json()
    assert status["state"] == "failed"
    assert status["error"] == "The recording took too long to process."
    assert not os.path.exists(seen_paths[0])


def test_call_job_is_private(app, fake_sarvam, monkeypatch):
    # Keep the job "working" so it is still there when the stranger asks.
    held = []
    monkeypatch.setattr(notes_api, "_start_thread", lambda target, *args: held.append((target, args)))
    with TestClient(app) as meera, TestClient(app) as stranger:
        job_id = _call(meera).json()["job_id"]
        assert stranger.get(f"/api/notes/call/{job_id}").status_code == 404
        assert meera.get(f"/api/notes/call/{job_id}").json()["state"] == "working"
        target, args = held[0]
        target(*args)  # finish the job so its audio is deleted
        assert not os.path.exists(args[1])


# ---------- approve ----------

def test_approve_saves_only_sent_cards(client):
    pid = _papa(client)
    r = client.post("/api/moments/approve", json={"cards": [
        {"person_id": pid, "text": "Burnt the dosa", "type": "funny"},
        {"person_id": pid, "text": "Eye check-up", "type": "follow_up", "event_date": "2026-12-29"},
    ]})
    assert r.status_code == 201
    assert r.json()["saved"] == 2
    moments = client.get(f"/api/people/{pid}").json()["moments"]
    assert {m["text"] for m in moments} == {"Burnt the dosa", "Eye check-up"}


def test_approve_needs_at_least_one_card(client):
    assert client.post("/api/moments/approve", json={"cards": []}).status_code == 422


def test_approve_refuses_empty_text(client):
    pid = _papa(client)
    r = client.post("/api/moments/approve", json={"cards": [{"person_id": pid, "text": " ", "type": "sweet"}]})
    assert r.status_code == 422


def test_approve_for_someone_elses_person_saves_nothing(app):
    with TestClient(app) as meera, TestClient(app) as stranger:
        pid = _papa(meera)
        r = stranger.post("/api/moments/approve", json={"cards": [
            {"person_id": pid, "text": "Sneaky", "type": "funny"}]})
        assert r.status_code == 404
        assert meera.get(f"/api/people/{pid}").json()["moments"] == []
