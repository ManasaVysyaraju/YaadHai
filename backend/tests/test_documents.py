"""Photos and documents to cards, with Sarvam replaced by fakes. All names and numbers are invented."""

import json
import os
import sqlite3
from datetime import date

import httpx
import pytest
from fastapi.testclient import TestClient

from app import documents, notes, notes_api, sarvam

TODAY = date(2026, 12, 28)
PEOPLE = [{"id": 1, "name": "Papa", "relation": "Father"}, {"id": 2, "name": "Nani", "relation": "Grandmother"}]
WEDDING = "Rohan weds Priya\n\nSunday, 14th February 2027\n\nMuhurat at 7:30 PM\n\nLotus Garden Hall, Jaipur"
MEDICINE = "Date: 20/12/2026\nTab. Metformin 500 mg 1-0-1\nTab. Telmisartan 40 mg 1-0-0\nNext visit: 20/01/2027"
PAPA = {"name": "Papa", "relation": "Father", "phone": "+91 90000 00001",
        "call_gap_days": 3, "allowed_days": [0, 1, 2, 3, 4, 5, 6]}


def draft(text, lines, **more):
    return {"person": None, "text": text, "type": "follow_up", "when": None, "tense": "future", "lines": lines, **more}


WEDDING_DRAFT = draft("Rohan and Priya's wedding, 7:30 PM at Lotus Garden Hall, Jaipur",
                      WEDDING.split("\n\n"), when="Sunday, 14th February 2027")


@pytest.fixture()
def answer(monkeypatch):
    """Set what the AI answers. Returns the messages it was sent."""
    def use(*drafts):
        seen = []
        monkeypatch.setattr(sarvam, "chat", lambda m, **kw: seen.append(m) or json.dumps({"moments": drafts}))
        return seen
    return use


def find(text, instruction="", default=1):
    return documents.find_cards(text, instruction, TODAY, PEOPLE, default)


# ---------- finding cards ----------

def test_a_wedding_card_becomes_a_dated_follow_up(answer):
    answer(WEDDING_DRAFT)
    [card] = find(WEDDING)
    assert card["text"] == WEDDING_DRAFT["text"]
    assert (card["type"], card["event_date"], card["date_unclear"]) == ("follow_up", "2027-02-14", False)
    assert "Rohan weds Priya" in card["quote"]


def test_a_medicine_sheet_becomes_a_list_to_buy(answer):
    answer(draft("Buy medicines: Metformin 500 mg, Telmisartan 40 mg", MEDICINE.split("\n")[1:3]))
    [card] = find(MEDICINE)
    assert card["text"] == "Buy medicines: Metformin 500 mg, Telmisartan 40 mg"
    assert (card["type"], card["event_date"]) == ("follow_up", None)


def test_a_wrong_strength_shows_the_documents_own_words(answer):
    answer(draft("Buy Metformin 850 mg", ["Tab. Metformin 500 mg 1-0-1"]))
    assert find(MEDICINE)[0]["text"] == "Tab. Metformin 500 mg 1-0-1"


def test_a_doubtful_card_shows_the_documents_own_words(answer, monkeypatch):
    answer(draft("Buy Metformin for sugar", ["Tab. Metformin 500 mg 1-0-1"]))
    monkeypatch.setattr(sarvam, "decide", lambda state, questions: dict.fromkeys(questions, 0.4))
    assert find(MEDICINE)[0]["text"] == "Tab. Metformin 500 mg 1-0-1"


def test_a_card_that_is_not_in_the_document_is_dropped(answer):
    answer(draft("Buy Paracetamol", ["Tab. Paracetamol"]))
    assert find(MEDICINE) == []


def test_a_date_from_elsewhere_is_asked_about(answer):
    answer(draft("Buy Metformin", ["Tab. Metformin 500 mg 1-0-1"], when="20/12/2026"))
    [card] = find(MEDICINE)
    assert card["event_date"] is None


def test_the_instruction_is_followed_and_can_give_the_person_and_date(answer):
    seen = answer(draft("Buy Metformin 500 mg", ["Tab. Metformin 500 mg 1-0-1"], person="Nani", when="2 January 2027"))
    [card] = find(MEDICINE, "Ask Nani about the first tablet on 2 January 2027")
    assert "Ask Nani about the first tablet" in seen[0][1]["content"]
    assert (card["person_id"], card["person_unclear"], card["event_date"]) == (2, False, "2027-01-02")


def test_a_name_nobody_wrote_is_not_used(answer):
    answer({**WEDDING_DRAFT, "person": "Nani"})
    [card] = find(WEDDING)
    assert (card["person_id"], card["person_unclear"]) == (1, True)


def test_sad_news_is_sensitive(answer):
    answer(draft("Surgery for Ramesh", ["Surgery: Ramesh"], type="funny"))
    assert find("Surgery: Ramesh")[0]["type"] == "sensitive"


def test_an_admit_card_is_not_sad_news():
    assert not notes.looks_sensitive("Exam admit card")
    assert notes.looks_sensitive("Nani was admitted")


def test_tables_become_plain_lines():
    table = "<table><tr><td>Metformin</td><td>500 mg</td></tr><tr><td>A &amp; D</td></tr></table>"
    assert documents.plain_text(table) == "Metformin 500 mg\nA & D"
    assert documents.plain_text("Sugar < 140") == "Sugar < 140"


def test_an_unreadable_answer_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(sarvam, "chat", lambda m, **kw: "sorry")
    with pytest.raises(sarvam.SarvamError, match="Please try again"):
        find(WEDDING)


# ---------- uploading ----------

@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setattr(notes_api, "_start_thread", lambda target, *args: target(*args))
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def paths(monkeypatch):
    seen = []

    def read(path, content_type):
        assert os.path.exists(path)
        seen.append((path, content_type))
        return WEDDING

    monkeypatch.setattr(sarvam, "read_document", read)
    return seen


def upload(client, name="my card.JPG", content=b"fake-image", **data):
    return client.post("/api/notes/document", data={"today": "2026-12-28", **data}, files={"file": (name, content)})


def status(client, response):
    return client.get(f"/api/notes/call/{response.json()['job_id']}").json()


def test_upload_gives_cards_deletes_the_file_and_saves_nothing(client, paths, answer):
    answer(WEDDING_DRAFT)
    papa = client.post("/api/people", json=PAPA).json()["id"]
    r = upload(client, person_id=papa)
    assert r.status_code == 202, r.text
    done = status(client, r)
    assert (done["state"], done["cards"][0]["person_id"]) == ("done", papa)
    [(path, content_type)] = paths
    assert content_type == "image/jpeg" and "my card" not in path
    assert not os.path.exists(os.path.dirname(path))
    assert client.get("/api/moments").json() == []


def test_the_file_is_deleted_when_a_later_step_fails(client, paths):
    failed = status(client, upload(client))  # the AI is off in tests
    assert failed["state"] == "failed" and failed["error"]
    assert not os.path.exists(paths[0][0])


def test_the_file_is_deleted_when_reading_fails(client, monkeypatch):
    seen = []

    def broken(path, content_type):
        seen.append(path)
        raise sarvam.SarvamError("Sarvam is busy.")

    monkeypatch.setattr(sarvam, "read_document", broken)
    assert status(client, upload(client))["error"] == "Sarvam is busy."
    assert not os.path.exists(seen[0])


def test_a_page_without_words_is_a_clear_error(client, monkeypatch):
    monkeypatch.setattr(sarvam, "read_document", lambda *a: "")
    assert "clearer photo" in status(client, upload(client))["error"]


def test_other_files_empty_files_and_large_files_are_refused(client, paths, monkeypatch):
    assert upload(client, name="notes.exe").status_code == 415
    assert upload(client, content=b"").status_code == 400
    monkeypatch.setattr("app.documents_api.MAX_BYTES", 3)
    r = upload(client)
    assert r.status_code == 413 and "file is too large" in r.json()["detail"]
    assert paths == []


def test_uploads_are_private(app, paths, answer):
    answer(WEDDING_DRAFT)
    with TestClient(app) as meera, TestClient(app) as stranger:
        papa = meera.post("/api/people", json=PAPA).json()["id"]
        assert upload(stranger, person_id=papa).status_code == 404
        job = upload(meera).json()["job_id"]
        assert stranger.get(f"/api/notes/call/{job}").status_code == 404


def test_saved_cards_show_they_came_from_a_document_even_in_an_older_database(tmp_path, monkeypatch):
    path = str(tmp_path / "old.db")
    monkeypatch.setenv("DATABASE_PATH", path)
    old = sqlite3.connect(path)
    old.execute(
        "CREATE TABLE records (id INTEGER PRIMARY KEY, user_id INTEGER NOT NULL, kind TEXT NOT NULL "
        "CHECK (kind IN ('voice_note', 'call', 'chat', 'typed')), created_at TEXT NOT NULL, summary TEXT)"
    )
    old.close()
    from app.main import app as fastapi_app

    with TestClient(fastapi_app) as client:
        papa = client.post("/api/people", json=PAPA).json()["id"]
        for source in ("document", "chat"):
            card = {"person_id": papa, "text": f"From {source}", "type": "follow_up"}
            assert client.post("/api/moments/approve", json={"cards": [card], "source": source}).status_code == 201
        kinds = {m["text"]: m["record"]["kind"] for m in client.get("/api/moments").json()}
    assert kinds == {"From document": "document", "From chat": "chat"}


# ---------- the Sarvam call ----------

def fake_api(monkeypatch, statuses, results=None):
    left = list(statuses)

    def handle(request):
        path = request.url.path
        assert request.headers["api-subscription-key"] == "test-key"
        if path.endswith("/parse"):
            return httpx.Response(201, json={"job_id": "j1", "status": "pending"})
        if path.endswith("/j1/status"):
            return httpx.Response(200, json={"status": left.pop(0)})
        return httpx.Response(200, json=results)

    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    monkeypatch.setattr(sarvam, "DOCUMENT_POLL_SECONDS", 0)
    monkeypatch.setattr(httpx, "HTTPTransport", lambda **kw: httpx.MockTransport(handle))


def test_reading_waits_and_keeps_the_reading_order(monkeypatch, tmp_path):
    page = {"blocks": [{"text": "second", "reading_order": 2}, {"text": "first", "reading_order": 1}]}
    fake_api(monkeypatch, ["pending", "running", "completed"], {"documents": [{"pages": [page]}]})
    file = tmp_path / "document.png"
    file.write_bytes(b"x")
    assert sarvam.read_document(str(file), "image/png") == "first\nsecond"


def test_a_document_sarvam_cannot_read_is_a_clear_error(monkeypatch, tmp_path):
    fake_api(monkeypatch, ["failed"])
    file = tmp_path / "document.png"
    file.write_bytes(b"x")
    with pytest.raises(sarvam.SarvamError, match="clearer photo"):
        sarvam.read_document(str(file), "image/png")
