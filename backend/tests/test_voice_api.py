"""Hearing and translating saved cards, with Sarvam replaced by fakes. All names are invented."""

import base64

import httpx
import pytest
from fastapi.testclient import TestClient

from app import sarvam

PAPA = {"name": "Papa", "relation": "Father", "phone": "+91 90000 00001",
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
def moment(client):
    pid = client.post("/api/people", json=PAPA).json()["id"]
    r = client.post(f"/api/people/{pid}/moments", json={"text": "Burnt the dosa", "type": "funny"})
    return r.json()["id"]


@pytest.fixture()
def spoken(monkeypatch):
    calls = []

    def speak(text, language):
        calls.append((text, language))
        return b"mp3"

    monkeypatch.setattr(sarvam, "translate", lambda text, language, names=(): f"[{language}] {text}")
    monkeypatch.setattr(sarvam, "speak", speak)
    return calls


def test_translate_card(client, moment, spoken):
    r = client.post(f"/api/moments/{moment}/translate", json={"language": "ta-IN"})
    assert r.status_code == 200
    assert r.json() == {"text": "[ta-IN] Burnt the dosa"}


def test_original_card_is_spoken_as_saved(client, moment, spoken):
    r = client.post(f"/api/moments/{moment}/speech", json={"language": "original"})
    assert r.json()["text"] == "Burnt the dosa"
    assert base64.b64decode(r.json()["audio"]) == b"mp3"
    assert spoken == [("Burnt the dosa", "en-IN")]


@pytest.mark.parametrize("text,language", [
    ("Papa ne dosa jala diya", "en-IN"),
    ("Papa ने dosa जला दिया", "hi-IN"),
    ("அப்பா dosa", "ta-IN"),
])
def test_original_card_uses_the_voice_for_its_script(client, spoken, text, language):
    pid = client.post("/api/people", json=PAPA).json()["id"]
    r = client.post(f"/api/people/{pid}/moments", json={"text": text, "type": "funny"})
    client.post(f"/api/moments/{r.json()['id']}/speech", json={"language": "original"})
    assert spoken == [(text, language)]


def test_spoken_text_matches_shown_text(client, moment, spoken):
    r = client.post(f"/api/moments/{moment}/speech", json={"language": "hi-IN"})
    assert spoken == [(r.json()["text"], "hi-IN")]
    assert r.json()["text"] == "[hi-IN] Burnt the dosa"


@pytest.mark.parametrize("path", ["translate", "speech"])
def test_other_visitors_cannot_use_a_card(app, client, moment, spoken, path):
    with TestClient(app) as stranger:
        r = stranger.post(f"/api/moments/{moment}/{path}", json={"language": "hi-IN"})
    assert r.status_code == 404
    assert spoken == []


@pytest.mark.parametrize("path", ["translate", "speech"])
def test_unknown_language_is_refused(client, moment, spoken, path):
    assert client.post(f"/api/moments/{moment}/{path}", json={"language": "fr-FR"}).status_code == 422


def test_sarvam_error_is_clear(client, moment, monkeypatch):
    def broken(text, language):
        raise sarvam.SarvamError("Sarvam is busy right now.")

    monkeypatch.setattr(sarvam, "speak", broken)
    r = client.post(f"/api/moments/{moment}/speech", json={})
    assert r.status_code == 502
    assert r.json()["detail"] == "Sarvam is busy right now."


@pytest.mark.parametrize("call", [sarvam.translate, sarvam.speak])
@pytest.mark.parametrize("status,body", [(429, {}), (200, {}), (200, {"audios": [], "translated_text": ""})])
def test_bad_sarvam_replies_become_clear_errors(monkeypatch, call, status, body):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(status, json=body))
    with pytest.raises(sarvam.SarvamError):
        call("Burnt the dosa", "hi-IN")
