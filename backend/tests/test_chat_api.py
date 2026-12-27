"""The Ask chat and the Prism checks, with Sarvam replaced by fakes. All names are invented."""

import json
import os

import httpx
import pytest
from fastapi.testclient import TestClient

from app import chat_api, notes, sarvam

REAL_DECIDE = sarvam.decide  # taken before conftest switches it off
PAPA = {"name": "Papa", "relation": "Father", "phone": "+91 90000 00001",
        "call_gap_days": 3, "allowed_days": [0, 1, 2, 3, 4, 5, 6], "last_call_date": "2026-12-25"}
TODAY = "2026-12-26"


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


def _moment(client, pid, text, type_="funny", event_date=None):
    r = client.post(f"/api/people/{pid}/moments", json={"text": text, "type": type_, "event_date": event_date})
    return r.json()["id"]


def _fake_chat(monkeypatch, *replies):
    """Answers with each reply in turn. Returns the prompts that were sent."""
    prompts, left = [], list(replies)

    def chat(messages, **_kw):
        prompts.append(messages)
        reply = left.pop(0)
        return reply if isinstance(reply, str) else json.dumps(reply)

    monkeypatch.setattr(sarvam, "chat", chat)
    return prompts


def _ask(client, text="Who should I call?"):
    return client.post("/api/chat", json={"messages": [{"role": "user", "text": text}], "today": TODAY})


def test_answer_comes_with_its_moments_and_person(client, papa, monkeypatch):
    mid = _moment(client, papa, "Eye check-up", "follow_up", "2026-12-29")
    prompts = _fake_chat(monkeypatch, {"reply": "Ask about the check-up.", "moment_ids": [mid, 999], "person_ids": [77]})
    body = _ask(client).json()
    assert body["reply"] == "Ask about the check-up."
    assert [m["id"] for m in body["moments"]] == [mid]  # made-up ids are dropped
    assert [p["name"] for p in body["people"]] == ["Papa"]
    assert body["cards"] == []
    facts = prompts[0][0]["content"]
    assert "Tuesday, 29 December 2026 (in 3 days)" in facts
    assert "Next call: Monday, 28 December 2026 (in 2 days)" in facts
    assert "90000" not in facts  # phone numbers stay here


def test_sensitive_moments_stay_out_of_the_chat(client, papa, monkeypatch):
    mid = _moment(client, papa, "Secret illness", "sensitive")
    prompts = _fake_chat(monkeypatch, {"reply": "Hi", "moment_ids": [mid]})
    assert _ask(client).json()["moments"] == []
    assert "Secret illness" not in prompts[0][0]["content"]
    assert "1 sensitive moment" in prompts[0][0]["content"]


def test_other_visitors_moments_are_never_used(app, client, papa, monkeypatch):
    mid = _moment(client, papa, "Burnt the dosa")
    prompts = _fake_chat(monkeypatch, {"reply": "Hi", "moment_ids": [mid], "person_ids": [papa]})
    with TestClient(app) as stranger:
        body = _ask(stranger).json()
    assert body["moments"] == [] and body["people"] == []
    assert "dosa" not in prompts[0][0]["content"].split("FACTS:")[-1]


def test_invented_answer_is_retried_then_replaced(client, papa, monkeypatch):
    prompts = _fake_chat(monkeypatch, {"reply": "Papa loves golf."}, {"reply": "Papa loves chess."})
    monkeypatch.setattr(sarvam, "decide", lambda state, questions: {"invented": 0.9})
    assert _ask(client).json()["reply"] == chat_api.NOT_SURE
    assert len(prompts) == 2


def test_news_becomes_draft_cards_and_saves_nothing(client, papa, monkeypatch):
    card = {"person": "Papa", "text": "Burnt the dosa", "type": "funny", "when": None,
            "tense": "past", "quote": "Papa burnt the dosa"}
    _fake_chat(monkeypatch, {"reply": "Oh no!", "news": True}, {"moments": [card]})
    cards = _ask(client, "Papa burnt the dosa").json()["cards"]
    assert [(c["person_id"], c["type"]) for c in cards] == [(papa, "funny")]
    assert client.get("/api/moments").json() == []


def test_adding_someone_gives_a_form_and_saves_nothing(client, papa, monkeypatch):
    prompts = _fake_chat(monkeypatch, {"reply": "Check the form.", "new_people": [
        {"name": "Nani", "relation": "Grandmother", "every_days": "7"}, {"name": "Papa"}, "junk"]})
    body = _ask(client, "Add Nani, +91 90000 00002, and call her every week").json()
    # The relation was never said, and Papa is already saved.
    assert body["new_people"] == [{"name": "Nani", "relation": "", "phone": "+91 90000 00002", "call_gap_days": 7}]
    assert "00002" not in json.dumps(prompts)
    assert [p["name"] for p in client.get("/api/people").json()] == ["Papa"]


def test_adding_someone_already_saved_says_so(client, papa, monkeypatch):
    _fake_chat(monkeypatch, {"reply": "Check the form below.", "new_people": [{"name": "papa"}]})
    body = _ask(client, "Add papa").json()
    assert body["reply"] == "You've already added papa." and body["new_people"] == []


def test_a_form_never_claims_the_person_is_added(client, monkeypatch):
    _fake_chat(monkeypatch, {"reply": "Dadi ko add kar diya hai.", "new_people": [{"name": "Dadi"}]})
    assert _ask(client, "Dadi ko add karo").json()["reply"] == "Here's a form for Dadi. Check it and tap Save person."


def test_news_always_gives_a_card_in_the_users_words(client, papa, monkeypatch):
    _fake_chat(monkeypatch, {"reply": "Lovely!", "news": True}, {"moments": []})
    cards = _ask(client, "Papa sang today").json()["cards"]
    assert [(c["text"], c["person_id"]) for c in cards] == [("Papa sang today", papa)]


@pytest.mark.parametrize("text,reply", [
    ("to dad add a new moment", "Sure! What happened with Papa?"),
    ("Add moment to dad", "Sure! What happened with Papa?"),
    ("Add a new moment to diary.", "Sure! What happened, and who is it about?"),
    ("Can you add a memory for me?", "Sure! What happened, and who is it about?"),
    ("papa ke liye moment add karo", "Zaroor! Papa ke saath kya hua?"),
])
def test_asking_to_add_a_moment_never_depends_on_the_ai(client, papa, monkeypatch, text, reply):
    prompts = _fake_chat(monkeypatch)
    assert _ask(client, text).json()["reply"] == reply
    assert prompts == []


@pytest.mark.parametrize("text", [
    "Add to my diary: Papa sang today", "Add a new person", "What moments do I have?", "Add a moment for Chacha",
])
def test_anything_more_is_left_to_the_ai(client, papa, monkeypatch, text):
    prompts = _fake_chat(monkeypatch, {"reply": "Okay."})
    _ask(client, text)
    assert len(prompts) == 1


def test_adding_a_moment_with_nobody_saved_opens_the_person_form(client, monkeypatch):
    _fake_chat(monkeypatch)
    assert len(_ask(client, "Add a moment").json()["new_people"]) == 1


@pytest.mark.parametrize("last,moments,count", [
    ("Papa sang today", [{"person": "Papa", "text": "Sang", "type": "sweet", "quote": "Papa sang today"}], 1),
    ("Never mind", [], 0),
])
def test_the_answer_to_what_happened_becomes_a_card(client, papa, monkeypatch, last, moments, count):
    _fake_chat(monkeypatch, {"reply": "Okay!", "news": False}, {"moments": moments})
    body = client.post("/api/chat", json={"today": TODAY, "messages": [
        {"role": "user", "text": "Add a new moment to diary."}, {"role": "assistant", "text": "What happened?"},
        {"role": "user", "text": last}]}).json()
    assert len(body["cards"]) == count


def test_a_date_said_while_asking_lands_on_the_card(client, papa, monkeypatch):
    card = {"person": None, "text": "Sang", "type": "sweet", "when": "today", "quote": "He sang a song"}
    _fake_chat(monkeypatch, {"reply": "Lovely!", "news": True}, {"moments": [card]})
    request = "Add a moment for Papa on 5 Jan"
    question = _ask(client, request).json()["reply"]
    assert question == "Sure! What happened with Papa?"
    body = client.post("/api/chat", json={"today": TODAY, "messages": [
        {"role": "user", "text": request}, {"role": "assistant", "text": question},
        {"role": "user", "text": "He sang a song"}]}).json()
    assert body["cards"][0]["event_date"] == "2027-01-05"  # and not the "today" the AI made up


def test_a_number_is_not_guessed_between_two_people(client, monkeypatch):
    _fake_chat(monkeypatch, {"reply": "Check the forms.", "new_people": [{"name": "Nani"}, {"name": "Dadi"}]})
    drafts = _ask(client, "Add Nani and Dadi 9000000002").json()["new_people"]
    assert [(d["name"], d["phone"]) for d in drafts] == [("Nani", ""), ("Dadi", "")]


def test_adding_someone_unnamed_gives_a_blank_form(client, monkeypatch):
    _fake_chat(monkeypatch, {"reply": "Who is it?", "new_people": [{"name": "Ramesh", "every_days": 500}]})
    assert _ask(client, "Add a new person").json()["new_people"] == [
        {"name": "", "relation": "", "phone": "", "call_gap_days": None}]


def test_he_means_the_person_named_just_before(client, papa, monkeypatch):
    client.post("/api/people", json={**PAPA, "name": "Nani", "relation": ""})
    card = {"person": None, "text": "Bought a scooter", "type": "sweet", "quote": "He bought a scooter"}
    _fake_chat(monkeypatch, {"reply": "Lovely!", "news": True}, {"moments": [card]})
    body = client.post("/api/chat", json={"today": TODAY, "messages": [
        {"role": "user", "text": "Add a moment for Papa"}, {"role": "assistant", "text": "What happened?"},
        {"role": "user", "text": "He bought a scooter"}]}).json()
    assert [(c["person_id"], c["person_unclear"]) for c in body["cards"]] == [(papa, True)]


def test_unreadable_answers_become_a_clear_error(client, monkeypatch):
    _fake_chat(monkeypatch, '{"reply": ', "{broken}")
    r = _ask(client)
    assert r.status_code == 502 and "try again" in r.json()["detail"]


def test_ids_written_as_words_are_read(client, papa, monkeypatch):
    mid = _moment(client, papa, "Burnt the dosa")
    prompts = _fake_chat(monkeypatch, {"reply": "Call Papa.", "moment_ids": [f"Moment {mid}", "none"],
                                       "person_ids": f"Person {papa}", "news": None})
    body = _ask(client).json()
    assert [m["id"] for m in body["moments"]] == [mid]
    assert [p["id"] for p in body["people"]] == [papa]
    assert len(prompts) == 1


def test_a_plain_words_answer_is_used(client, monkeypatch):
    _fake_chat(monkeypatch, "Call Nani on Tuesday.")
    assert _ask(client).json()["reply"] == "Call Nani on Tuesday."


@pytest.mark.parametrize("text,chance,language", [
    ("Who should I call?", 0.95, "in English."),
    ("Kisko call karun?", 0.05, "such as Hinglish"),
    ("யாரை call செய்யணும்?", 0.95, "in Tamil."),
])
def test_reply_language_follows_the_message(client, monkeypatch, text, chance, language):
    prompts = _fake_chat(monkeypatch, {"reply": "Hi"})
    monkeypatch.setattr(sarvam, "decide", lambda state, questions: {k: chance if k == "english" else 0 for k in questions})
    _ask(client, text)
    assert language in prompts[0][-1]["content"]


def test_last_message_must_be_the_users(client):
    r = client.post("/api/chat", json={"messages": [{"role": "assistant", "text": "Hi"}]})
    assert r.status_code == 422


@pytest.mark.parametrize("fails", [False, True])
def test_spoken_question_is_deleted_even_on_failure(client, papa, monkeypatch, fails):
    seen = []

    def dictate(path, content_type, words=()):
        assert os.path.exists(path)
        seen.append((path, list(words)))
        if fails:
            raise sarvam.SarvamError("Sarvam is busy right now.")
        return "Who should I call?"

    monkeypatch.setattr(sarvam, "dictate", dictate)
    r = client.post("/api/chat/dictate", files={"audio": ("q.webm", b"fake", "audio/webm;codecs=opus")})
    assert r.status_code == (502 if fails else 200)
    assert seen[0][1] == ["Papa", "Father"]
    assert not os.path.exists(seen[0][0])


def test_reply_is_read_aloud(client, monkeypatch):
    monkeypatch.setattr(sarvam, "speak", lambda text, language: language.encode())
    assert client.post("/api/chat/speech", json={"text": "नमस्ते"}).json()["audio"] == "aGktSU4="  # hi-IN


# ---------- Prism ----------

def test_prism_can_only_make_cards_sensitive():
    cards = [{"text": "Chacha lost his job", "type": "follow_up"},
             {"text": "Burnt the dosa", "type": "funny"},
             {"text": "Was admitted", "type": "sensitive"}]
    asked = {}

    def decide(state, questions):
        asked.update(questions)
        return {"m0": 0.97, "m1": 0.04}

    notes.mark_sensitive(cards, decide)
    assert [c["type"] for c in cards] == ["sensitive", "funny", "sensitive"]
    assert set(asked) == {"m0", "m1"}


def test_cards_survive_when_prism_is_down():
    cards = [{"text": "Burnt the dosa", "type": "funny"}]
    notes.mark_sensitive(cards)
    assert cards[0]["type"] == "funny"


def test_decide_reads_prism_answers(monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    reply = {"answers": {"a": {"type": "noul", "noul": 0.9}}}
    monkeypatch.setattr(httpx, "post", lambda *a, **k: httpx.Response(200, json=reply))
    assert REAL_DECIDE("x", {"a": "?"}) == {"a": 0.9}
    with pytest.raises(sarvam.SarvamError):
        REAL_DECIDE("x", {"missing": "?"})
