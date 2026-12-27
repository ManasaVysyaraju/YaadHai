"""API tests: people, typed moments, nudge preview and session privacy.

All names and phone numbers are invented.
"""

from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


PAPA = {
    "name": "Papa",
    "relation": "Father",
    "phone": "+91 90000 00001",
    "call_gap_days": 3,
    "allowed_days": [0, 1, 2, 4, 5, 6],  # Thursdays off
    "preferred_time": "19:30",
    "last_call_date": "2026-12-28",
}


def test_add_and_list_person(client):
    r = client.post("/api/people", json=PAPA)
    assert r.status_code == 201
    people = client.get("/api/people", params={"today": "2026-12-28"}).json()
    assert len(people) == 1
    assert people[0]["name"] == "Papa"
    assert people[0]["next_nudge_date"] == "2027-01-01"


def test_person_needs_an_allowed_day(client):
    r = client.post("/api/people", json={**PAPA, "allowed_days": []})
    assert r.status_code == 422


def test_bad_phone_is_rejected(client):
    r = client.post("/api/people", json={**PAPA, "phone": "call me"})
    assert r.status_code == 422


def test_add_typed_moment_and_preview(client):
    pid = client.post("/api/people", json=PAPA).json()["id"]
    r = client.post(
        f"/api/people/{pid}/moments",
        json={"text": "Burnt the dosa and blamed the pan", "type": "funny"},
    )
    assert r.status_code == 201
    person = client.get(f"/api/people/{pid}").json()
    assert [m["text"] for m in person["moments"]] == ["Burnt the dosa and blamed the pan"]
    listed = client.get("/api/people").json()[0]
    assert listed["moment_count"] == 1
    assert listed["latest_moment"]["text"] == "Burnt the dosa and blamed the pan"

    assert client.get("/api/nudge/preview", params={"date": "2026-12-31"}).json()["nudge"] is None
    nudge = client.get("/api/nudge/preview", params={"date": "2027-01-01"}).json()["nudge"]
    assert nudge["person"]["name"] == "Papa"
    assert nudge["moment"]["type"] == "funny"
    assert nudge["tone"] == "playful"


def test_dated_follow_up_moves_nudge_earlier(client):
    nani = {**PAPA, "name": "Nani", "phone": "+91 90000 00002", "call_gap_days": 7,
            "allowed_days": list(range(7)), "last_call_date": "2026-12-27"}
    pid = client.post("/api/people", json=nani).json()["id"]
    client.post(
        f"/api/people/{pid}/moments",
        json={"text": "Eye check-up", "type": "follow_up", "event_date": "2026-12-29"},
    )
    person = client.get(f"/api/people/{pid}", params={"today": "2026-12-28"}).json()
    assert person["next_nudge_date"] == "2026-12-30"


def test_empty_moment_is_rejected(client):
    pid = client.post("/api/people", json=PAPA).json()["id"]
    r = client.post(f"/api/people/{pid}/moments", json={"text": "   ", "type": "sweet"})
    assert r.status_code == 422


def test_sessions_are_private(app):
    with TestClient(app) as meera, TestClient(app) as stranger:
        pid = meera.post("/api/people", json=PAPA).json()["id"]
        meera.post(f"/api/people/{pid}/moments", json={"text": "Saved a laddoo", "type": "sweet"})

        assert stranger.get("/api/people").json() == []
        assert stranger.get(f"/api/people/{pid}").status_code == 404
        r = stranger.post(f"/api/people/{pid}/moments", json={"text": "x", "type": "funny"})
        assert r.status_code == 404
        assert stranger.get("/api/nudge/preview", params={"date": "2027-01-01"}).json()["nudge"] is None

        assert len(meera.get("/api/people").json()) == 1


def test_session_cookie_is_http_only(client):
    r = client.get("/api/people")
    cookie = r.headers["set-cookie"]
    assert "yh_session=" in cookie
    assert "HttpOnly" in cookie


NANI = {**PAPA, "name": "Nani", "relation": "Grandmother", "phone": "+91 90000 00002",
        "call_gap_days": 7, "allowed_days": [0, 1, 2, 3, 4, 5, 6], "last_call_date": "2026-12-27"}


def test_calendar_shows_the_event_and_the_call_after_it(client):
    pid = client.post("/api/people", json=NANI).json()["id"]
    client.post(
        f"/api/people/{pid}/moments",
        json={"text": "Has an eye check-up", "type": "follow_up", "event_date": "2026-12-29"},
    )
    items = client.get("/api/calendar", params={"today": "2026-12-28"}).json()
    assert [(i["kind"], i["date"]) for i in items] == [
        ("event", "2026-12-29"),
        ("call", "2026-12-30"),
    ]
    assert items[0]["moment"]["text"] == "Has an eye check-up"
    assert items[1]["person"]["name"] == "Nani"
    assert [m["text"] for m in items[1]["ask_about"]] == ["Has an eye check-up"]


def test_all_moments_lists_every_person_newest_first(client):
    papa_id = client.post("/api/people", json=PAPA).json()["id"]
    nani_id = client.post("/api/people", json=NANI).json()["id"]
    client.post(f"/api/people/{papa_id}/moments", json={"text": "Blamed the pan", "type": "funny"})
    client.post(f"/api/people/{nani_id}/moments", json={"text": "Saved a laddoo", "type": "sweet"})
    moments = client.get("/api/moments").json()
    assert [(m["person"]["name"], m["text"]) for m in moments] == [
        ("Nani", "Saved a laddoo"),
        ("Papa", "Blamed the pan"),
    ]


def test_calendar_and_moments_are_private(app):
    with TestClient(app) as a, TestClient(app) as b:
        pid = a.post("/api/people", json=NANI).json()["id"]
        a.post(
            f"/api/people/{pid}/moments",
            json={"text": "Has an eye check-up", "type": "follow_up", "event_date": "2026-12-29"},
        )
        assert b.get("/api/moments").json() == []
        assert b.get("/api/calendar").json() == []


def test_requests_at_the_same_time_all_work(client):
    client.post("/api/people", json=NANI)
    paths = ["/api/people", "/api/moments", "/api/calendar"] * 20
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda path: client.get(path).status_code, paths))
    assert codes == [200] * len(paths)


def test_home_card_skips_sensitive_moments(client):
    pid = client.post("/api/people", json=PAPA).json()["id"]
    client.post(f"/api/people/{pid}/moments", json={"text": "Money trouble", "type": "sensitive"})
    listed = client.get("/api/people").json()[0]
    assert listed["latest_moment"] is None and listed["moment_count"] == 1
    client.post(f"/api/people/{pid}/moments", json={"text": "Burnt the dosa", "type": "funny"})
    client.post(f"/api/people/{pid}/moments", json={"text": "Lost his job", "type": "sensitive"})
    assert client.get("/api/people").json()[0]["latest_moment"]["text"] == "Burnt the dosa"


def test_calendar_call_has_the_last_moment_or_a_question(client):
    pid = client.post("/api/people", json=PAPA).json()["id"]

    def call():
        items = client.get("/api/calendar", params={"today": "2026-12-28"}).json()
        return next(i for i in items if i["kind"] == "call")

    assert call()["last_moment"] is None and call()["question"].endswith("?")
    for text, type_, day in [("Burnt the dosa", "funny", None), ("Money trouble", "sensitive", None),
                             ("Birthday", "sweet", "2027-02-01")]:
        client.post(f"/api/people/{pid}/moments", json={"text": text, "type": type_, "event_date": day})
    assert call()["last_moment"]["text"] == "Burnt the dosa"
