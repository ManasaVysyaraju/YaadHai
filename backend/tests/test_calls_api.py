"""The call card, "Not today" and "Did you talk?". All names and numbers are invented."""

import base64

import pytest
from fastapi.testclient import TestClient

from app import sarvam

TODAY = "2026-12-30"  # a Wednesday
PAPA = {"name": "Papa", "relation": "Father", "phone": "+91 90000 00001",
        "call_gap_days": 3, "allowed_days": [0, 1, 2, 3, 4, 5, 6], "last_call_date": "2026-12-20"}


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


def add(client, pid, text, type_, event_date=None):
    body = {"text": text, "type": type_, "event_date": event_date}
    return client.post(f"/api/people/{pid}/moments", json=body).json()["id"]


def card(client, pid, today=TODAY):
    return client.get(f"/api/people/{pid}/card", params={"today": today}).json()


def called(client, pid, ids=(), day=TODAY):
    return client.post(f"/api/people/{pid}/called", json={"date": day, "moment_ids": list(ids)})


def due(client, pid, today=TODAY):
    return client.get(f"/api/people/{pid}", params={"today": today}).json()["next_nudge_date"]


def test_card_has_a_follow_up_a_happy_memory_and_a_question(client, papa):
    add(client, papa, "Eye check-up", "follow_up", "2026-12-29")
    add(client, papa, "Burnt the dosa", "funny")
    c = card(client, papa)
    assert c["person"]["name"] == "Papa"
    assert c["follow_up"]["text"] == "Eye check-up"
    assert c["happy_memory"]["text"] == "Burnt the dosa"
    assert c["question"].endswith("?")


def test_card_without_moments_still_has_a_question(client, papa):
    c = card(client, papa)
    assert c["follow_up"] is None and c["happy_memory"] is None and c["question"]


def test_card_leaves_out_sensitive_and_future_moments(client, papa):
    add(client, papa, "Money trouble", "sensitive")
    add(client, papa, "Eye check-up", "follow_up", "2027-01-05")
    assert card(client, papa)["follow_up"] is None


def test_card_never_shows_another_persons_moment(client, papa):
    nani = client.post("/api/people", json={**PAPA, "name": "Nani"}).json()["id"]
    add(client, nani, "Saved the last laddoo", "sweet")
    assert card(client, papa)["happy_memory"] is None


def test_talking_updates_the_last_call_and_uses_the_moments(client, papa):
    ids = [add(client, papa, "Eye check-up", "follow_up", "2026-12-29"), add(client, papa, "Dosa", "funny")]
    assert called(client, papa, ids).json() == {"last_call_date": TODAY}
    assert due(client, papa) == "2027-01-02"
    c = card(client, papa, "2027-01-02")
    assert c["follow_up"] is None and c["happy_memory"] is None
    assert card(client, papa, "2027-01-29")["happy_memory"]["text"] == "Dosa"


def test_a_call_before_the_checkup_keeps_the_follow_up(client, papa):
    checkup = add(client, papa, "Eye check-up", "follow_up", TODAY)
    called(client, papa, [checkup])
    assert due(client, papa) == "2026-12-31"
    assert card(client, papa, "2026-12-31")["follow_up"]["id"] == checkup


def test_a_follow_up_not_asked_about_does_not_ask_for_a_second_call_today(client, papa):
    add(client, papa, "Eye check-up", "follow_up", "2026-12-28")
    called(client, papa)
    assert due(client, papa) == "2026-12-31"


def test_answering_twice_or_late_is_safe(client, papa):
    called(client, papa)
    called(client, papa)
    called(client, papa, day="2026-12-29")
    person = client.get(f"/api/people/{papa}", params={"today": TODAY}).json()
    assert person["last_call_date"] == TODAY
    assert person["next_nudge_date"] == "2027-01-02"


def test_not_today_moves_to_the_next_allowed_day(client):
    pid = client.post("/api/people", json={**PAPA, "allowed_days": [0, 1, 2, 4]}).json()["id"]  # no Thursday
    r = client.post(f"/api/people/{pid}/not-today", json={"date": TODAY})
    assert r.json() == {"snoozed_until": "2027-01-01"}
    assert due(client, pid) == "2027-01-01"
    assert client.get(f"/api/people/{pid}").json()["last_call_date"] == "2026-12-20"
    assert client.get("/api/nudge/preview", params={"date": TODAY}).json()["nudge"] is None


def test_spoken_card_has_the_words_on_screen(client, papa, monkeypatch):
    spoken = []
    monkeypatch.setattr(sarvam, "speak", lambda text, lang: spoken.append((text, lang)) or b"mp3")
    add(client, papa, "Papa ने dosa जला दिया", "funny")
    r = client.post(f"/api/people/{papa}/card/speech", json={"date": TODAY})
    assert base64.b64decode(r.json()["audio"]) == b"mp3"
    assert spoken == [("Papa ने dosa जला दिया\n" + card(client, papa)["question"], "hi-IN")]


def test_speech_error_is_clear(client, papa, monkeypatch):
    def broken(text, language):
        raise sarvam.SarvamError("Sarvam is busy right now.")

    monkeypatch.setattr(sarvam, "speak", broken)
    r = client.post(f"/api/people/{papa}/card/speech", json={"date": TODAY})
    assert r.status_code == 502 and r.json()["detail"] == "Sarvam is busy right now."


def test_other_visitors_are_kept_out(app, client, papa):
    with TestClient(app) as stranger:
        assert stranger.get(f"/api/people/{papa}/card").status_code == 404
        for path in ("card/speech", "not-today", "called"):
            assert stranger.post(f"/api/people/{papa}/{path}", json={"date": TODAY}).status_code == 404
    assert client.get(f"/api/people/{papa}").json()["last_call_date"] == "2026-12-20"


def test_a_call_cannot_use_another_persons_moment(client, papa):
    nani = client.post("/api/people", json={**PAPA, "name": "Nani"}).json()["id"]
    laddoo = add(client, nani, "Saved the last laddoo", "sweet")
    called(client, papa, [laddoo])
    assert card(client, nani)["happy_memory"]["id"] == laddoo
