"""The sample call and family. Sarvam is replaced by fakes; every name is invented."""

import io
import json
import wave

import pytest
from fastapi.testclient import TestClient

from app import notes_api, sample_call, sarvam

SUNDAY = "2026-12-27"


def tone(rate=8000):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x01\x00" * 80)
    return out.getvalue()


@pytest.fixture()
def spoken(monkeypatch):
    calls = []
    monkeypatch.setattr(sarvam, "speak", lambda *a: calls.append(a) or tone())
    return calls


@pytest.fixture()
def app(tmp_path, monkeypatch, spoken):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(sample_call, "AUDIO_PATH", tmp_path / "sample.wav")
    monkeypatch.setattr(notes_api, "_start_thread", lambda target, *args: target(*args))
    transcript = "\n".join(f"Speaker {1 if who == 'Papa' else 2}: {text}" for who, text in sample_call.LINES)
    monkeypatch.setattr(sarvam, "transcribe_call", lambda path, terms: transcript)
    found = {"moments": [
        {"person": None, "text": "Burnt the dosa", "type": "funny",
         "quote": "aaj subah maine phir dosa jala diya", "when": None},
        {"person": "Nani", "text": "Eye check-up", "type": "follow_up",
         "quote": "Nani ka eye check-up Tuesday ko hai", "when": "Tuesday"},
    ]}
    monkeypatch.setattr(sarvam, "chat", lambda *a, **k: json.dumps(found))
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


def read_call(client):
    r = client.post("/api/sample/call", json={"date": SUNDAY})
    assert r.status_code == 202
    ids = {p["name"]: p["id"] for p in r.json()["people"]}
    return ids, client.get(f"/api/notes/call/{r.json()['job_id']}").json()


def save(client, cards):
    keep = [{k: c[k] for k in ("person_id", "text", "type", "event_date")} for c in cards]
    return client.post("/api/moments/approve", json={"cards": keep, "source": "call", "summary": "A call."})


def test_audio_is_made_once_with_two_voices(client, spoken):
    for _ in range(2):
        r = client.get("/api/sample/call.wav")
        assert r.status_code == 200 and r.content[:4] == b"RIFF"
    assert len(spoken) == len(sample_call.LINES)
    assert {c[2] for c in spoken} == set(sample_call.VOICES.values())


def test_sample_call_makes_cards_about_the_sample_family(client):
    ids, job = read_call(client)
    assert job["state"] == "done"
    dosa, checkup = job["cards"]
    assert dosa["person_id"] == ids["Papa"]
    assert (checkup["person_id"], checkup["event_date"]) == (ids["Nani"], "2026-12-29")
    assert client.get("/api/moments").json() == []  # nothing is saved before approval


def test_kept_sample_cards_reach_papas_call_card(client):
    ids, job = read_call(client)
    save(client, job["cards"])
    card = client.get(f"/api/people/{ids['Papa']}/card", params={"today": SUNDAY}).json()
    assert "dosa" in card["happy_memory"]["text"]


def test_the_shared_recording_survives_a_run(client):
    read_call(client)
    assert sample_call.AUDIO_PATH.exists()


def test_trying_twice_keeps_one_family(client):
    assert read_call(client)[0] == read_call(client)[0]
    assert len(client.get("/api/people").json()) == 3


def test_own_papa_is_not_mixed_up_and_survives_removal(client):
    own = client.post("/api/people", json={"name": "Papa", "relation": "Father", "phone": "+91 90000 00001",
                                           "call_gap_days": 3, "allowed_days": [0]}).json()["id"]
    client.post(f"/api/people/{own}/moments", json={"text": "Fixed the radio", "type": "sweet"})
    ids, job = read_call(client)
    assert own not in ids.values() and job["cards"][0]["person_id"] == ids["Papa"]
    save(client, job["cards"])
    assert client.delete("/api/sample").status_code == 204
    assert [p["id"] for p in client.get("/api/people").json()] == [own]
    left = client.get("/api/moments").json()
    assert [m["text"] for m in left] == ["Fixed the radio"] and left[0]["record"]
    assert client.get("/api/sample").json()["people"] == []


def test_other_visitors_are_not_affected(app, client):
    read_call(client)
    with TestClient(app) as stranger:
        assert stranger.get("/api/sample").json()["people"] == []
        stranger.delete("/api/sample")
    assert len(client.get("/api/people").json()) == 3


def test_only_the_sample_family_is_marked(client):
    client.post("/api/people", json={"name": "Dadi", "relation": "", "phone": "+91 90000 00004",
                                     "call_gap_days": 3, "allowed_days": [0]})
    read_call(client)
    people = client.get("/api/people").json()
    assert {p["name"]: p["sample"] for p in people} == {"Dadi": False, "Papa": True, "Mummy": True, "Nani": True}


def test_the_day_after_the_checkup_the_reason_is_nani(client):
    ids, job = read_call(client)
    save(client, job["cards"])
    nudge = client.get("/api/nudge/preview", params={"date": "2026-12-30"}).json()["nudge"]
    assert nudge["person"]["id"] == ids["Nani"] and "check-up" in nudge["moment"]["text"]


def test_sample_numbers_cannot_reach_anyone(client):
    read_call(client)
    assert all(p["phone"].startswith("+91 0") for p in client.get("/api/people").json())


def test_sarvam_error_is_clear_and_leaves_nothing(client, monkeypatch):
    def broken(*a):
        raise sarvam.SarvamError("Sarvam is busy right now.")

    monkeypatch.setattr(sarvam, "speak", broken)
    r = client.post("/api/sample/call", json={"date": SUNDAY})
    assert r.status_code == 502 and r.json()["detail"] == "Sarvam is busy right now."
    assert client.get("/api/people").json() == []
    assert client.get("/api/sample/call.wav").status_code == 502


def test_older_databases_get_the_sample_column(tmp_path, monkeypatch):
    from app import db

    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "old.db"))
    with db.connect() as conn:
        conn.executescript(db.SCHEMA.replace("sample         INTEGER NOT NULL DEFAULT 0", "old INTEGER"))
    db.init_db()
    with db.connect() as conn:
        assert "sample" in {c["name"] for c in conn.execute("PRAGMA table_info(people)")}
