"""The "Ask Papa..." line, deleting, family names in translation and keeping awake. All names are invented."""

import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import asks, awake, dates, notes, sarvam

DAY = "2026-12-27"
LINE = "Ask Papa if the pan is still to blame."


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app.main import app

    with TestClient(app) as c:
        yield c


def add(client, name="Papa"):
    return client.post("/api/people", json={
        "name": name, "phone": "+91 00000 00001", "call_gap_days": 3, "allowed_days": [0, 1, 2, 3, 4, 5, 6]}).json()["id"]


def say(monkeypatch, *lines, invented=0.0):
    monkeypatch.setattr(sarvam, "chat", lambda *_a, **_k: json.dumps({"lines": list(lines)}))
    monkeypatch.setattr(sarvam, "decide", lambda _state, questions: {k: invented for k in questions})


def test_a_saved_moment_gets_a_line_that_is_shown_and_spoken(client, monkeypatch):
    say(monkeypatch, LINE)
    papa = add(client)
    client.post(f"/api/people/{papa}/moments", json={"text": "Burnt the dosa", "type": "funny"})
    memory = client.get(f"/api/people/{papa}/card?today={DAY}").json()["happy_memory"]
    assert (memory["text"], memory["ask"]) == ("Burnt the dosa", LINE)
    spoken = []
    monkeypatch.setattr(sarvam, "speak", lambda text, _lang: spoken.append(text) or b"mp3")
    client.post(f"/api/people/{papa}/card/speech", json={"date": DAY})
    assert spoken[0].startswith(LINE)


def test_each_kept_card_gets_its_own_line(client, monkeypatch):
    say(monkeypatch, LINE, "Ask Nani how the check-up went.")
    papa, nani = add(client), add(client, "Nani")
    client.post("/api/moments/approve", json={"cards": [
        {"person_id": papa, "text": "Burnt the dosa", "type": "funny"},
        {"person_id": nani, "text": "Check-up on Tuesday", "type": "follow_up", "event_date": "2026-12-29"}]})
    assert {m["person"]["name"]: m["ask"] for m in client.get("/api/moments").json()} == {
        "Papa": LINE, "Nani": "Ask Nani how the check-up went."}


@pytest.mark.parametrize("lines,invented", [
    ([LINE], 0.9), (["Papa burnt it."], 0), (["Ask Mummy about the dosa."], 0), (["Ask Papa " + "x" * 200], 0),
    ([], 0), ([None], 0)])
def test_a_doubtful_line_is_dropped(monkeypatch, lines, invented):
    say(monkeypatch, *lines, invented=invented)
    assert asks.write_asks([("Papa", "Burnt the dosa", "funny")]) == [None]


def test_no_line_without_sarvam_or_for_a_sensitive_moment(monkeypatch):
    assert asks.write_asks([("Papa", "Burnt the dosa", "funny")]) == [None]
    say(monkeypatch, LINE)
    assert asks.write_asks([("Papa", "In hospital", "sensitive")]) == [None]


def test_delete_a_moment_and_the_summary_that_mentions_it(client):
    papa = add(client)
    client.post("/api/moments/approve", json={"source": "call", "summary": "Papa burnt the dosa and sang.", "cards": [
        {"person_id": papa, "text": t, "type": "funny"} for t in ("Burnt the dosa", "Sang")]})
    first, second = client.get("/api/moments").json()
    assert client.delete(f"/api/moments/{first['id']}").status_code == 204
    [left] = client.get("/api/moments").json()
    assert left["id"] == second["id"] and left["record"]["summary"] is None
    assert client.delete(f"/api/moments/{first['id']}").status_code == 404


def test_delete_a_person_with_their_moments_only(client):
    papa, nani = add(client), add(client, "Nani")
    for who in (papa, nani):
        client.post(f"/api/people/{who}/moments", json={"text": "Sang", "type": "sweet"})
    assert client.delete(f"/api/people/{papa}").status_code == 204
    assert [p["name"] for p in client.get("/api/people").json()] == ["Nani"]
    assert [m["person"]["name"] for m in client.get("/api/moments").json()] == ["Nani"]


def test_nobody_can_delete_someone_elses_family(client):
    papa = add(client)
    moment = client.post(f"/api/people/{papa}/moments", json={"text": "Sang", "type": "sweet"}).json()["id"]
    with TestClient(client.app) as stranger:
        assert stranger.delete(f"/api/people/{papa}").status_code == 404
        assert stranger.delete(f"/api/moments/{moment}").status_code == 404
        assert stranger.delete("/api/everything").status_code == 204
    assert len(client.get("/api/moments").json()) == 1


def test_delete_everything(client):
    papa = add(client)
    client.post(f"/api/people/{papa}/moments", json={"text": "Sang", "type": "sweet"})
    assert client.delete("/api/everything").status_code == 204
    assert client.get("/api/people").json() == client.get("/api/moments").json() == []


def test_family_names_survive_translation(monkeypatch):
    sent = []

    def post(_url, **kw):
        sent.append(kw["json"]["input"])
        return httpx.Response(200, json={"translated_text": "@Papa ने @ Chintu को laddoo दिया"})

    monkeypatch.setattr(sarvam, "_key", lambda: "k")
    monkeypatch.setattr(httpx, "post", post)
    assert sarvam.translate("Papa gave Chintu a papaya", "hi-IN", ["Chintu"]) == "Papa ने Chintu को laddoo दिया"
    assert sent == ["@Papa gave @Chintu a papaya"]


def test_the_last_laddoo_is_not_a_date():
    assert dates.names_no_time("last") and dates.names_no_time("the last")
    assert not dates.names_no_time("last Tuesday") and not dates.names_no_time("next week")
    text = "Mummy ne last laddoo bacha ke rakha hai"
    card = {"person": "Mummy", "text": "Saved a laddoo", "type": "sweet", "when": "last", "quote": text}
    from datetime import date

    [found] = notes.find_moments(text, date(2026, 12, 27), [{"id": 1, "name": "Mummy", "relation": "Mother"}],
                                 chat=lambda _m: json.dumps({"moments": [card]}))
    assert found["date_unclear"] is False and found["when_said"] is None


def test_keep_awake_only_on_render(monkeypatch):
    started = []
    monkeypatch.setattr(awake.threading, "Thread", lambda **kw: started.append(kw["args"]) or type("T", (), {"start": lambda self: None})())
    monkeypatch.delenv("RENDER_EXTERNAL_URL", raising=False)
    assert awake.keep_awake() is False and started == []
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://example.invalid/")
    assert awake.keep_awake() is True and started == [("https://example.invalid/api/health",)]
