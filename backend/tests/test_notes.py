"""Five invented Hinglish notes through the card pipeline.

Sarvam 105B is replaced by fixed replies here, so these tests check our own
rules: only said facts, person and date matching, and sensitive labels.
scripts/try_notes.py runs the same notes against the real model.
"""

import json
from datetime import date

import pytest

from app import notes

TODAY = date(2026, 12, 26)  # Saturday
PEOPLE = [
    {"id": 1, "name": "Papa", "relation": "Father"},
    {"id": 2, "name": "Nani", "relation": "Grandmother"},
    {"id": 3, "name": "Mummy", "relation": "Mother"},
]


def fake_chat(*replies):
    calls = []

    def chat(messages):
        calls.append(messages)
        reply = replies[min(len(calls) - 1, len(replies) - 1)]
        return reply if isinstance(reply, str) else json.dumps(reply)

    chat.calls = calls
    return chat


# 1. The demo note: a funny card and a dated follow-up.
NOTE_DEMO = "Papa ne aaj phir dosa jala diya aur pan ko blame kiya. Aur Nani ka eye check-up Tuesday ko hai."


def test_demo_note_gives_funny_card_and_dated_follow_up():
    chat = fake_chat({"moments": [
        {"person": "Papa", "text": "Burnt the dosa again and blamed the pan", "type": "funny",
         "when": "aaj", "tense": "past", "quote": "Papa ne aaj phir dosa jala diya aur pan ko blame kiya"},
        {"person": "Nani", "text": "Eye check-up", "type": "follow_up",
         "when": "Tuesday", "tense": "future", "quote": "Nani ka eye check-up Tuesday ko hai"},
    ]})
    cards = notes.find_moments(NOTE_DEMO, TODAY, PEOPLE, chat=chat)
    assert [(c["person_id"], c["type"]) for c in cards] == [(1, "funny"), (2, "follow_up")]
    assert cards[1]["event_date"] == "2026-12-29"
    assert not any(c["person_unclear"] or c["date_unclear"] for c in cards)

    # Today's date and the saved people are sent to the model.
    user_msg = chat.calls[0][1]["content"]
    assert "Saturday, 26 December 2026" in user_msg
    assert "Papa (Father)" in user_msg and NOTE_DEMO in user_msg


# 2. A sad note: always sensitive, even if the model labels it otherwise.
NOTE_SAD = "Nani ki tabiyat theek nahi hai, kal raat hospital mein admit hui thi."


def test_sad_note_is_sensitive_even_if_model_mislabels_it():
    chat = fake_chat({"moments": [
        {"person": "Nani", "text": "Nani was admitted to hospital last night", "type": "follow_up",
         "when": "kal", "tense": "past", "quote": "kal raat hospital mein admit hui thi"},
    ]})
    [card] = notes.find_moments(NOTE_SAD, TODAY, PEOPLE, chat=chat)
    assert card["type"] == "sensitive"
    assert card["person_id"] == 2
    assert card["event_date"] == "2026-12-25"


# 3. Two people in one note, one of them not saved yet.
NOTE_TWO = "Mummy ne mere liye last laddoo bachake rakha. Bhaiya ka exam 29 tarikh ko hai."


def test_two_people_and_an_unsaved_person_is_flagged():
    chat = fake_chat({"moments": [
        {"person": "Mummy", "text": "Saved the last laddoo for you", "type": "sweet",
         "when": None, "tense": "past", "quote": "Mummy ne mere liye last laddoo bachake rakha"},
        {"person": "Bhaiya", "text": "Exam on the 29th", "type": "follow_up",
         "when": "29 tarikh", "tense": "future", "quote": "Bhaiya ka exam 29 tarikh ko hai"},
    ]})
    sweet, exam = notes.find_moments(NOTE_TWO, TODAY, PEOPLE, default_person_id=1, chat=chat)
    assert sweet["person_id"] == 3 and sweet["type"] == "sweet"
    assert exam["person_id"] is None  # Bhaiya is not saved: ask, do not guess Papa
    assert exam["person_unclear"] is True
    assert exam["person_said"] == "Bhaiya"
    assert exam["event_date"] == "2026-12-29"


# 4. The model invents a detail that was never said: the card is dropped.
NOTE_INVENTED = "Papa ne naya phone liya, bahut khush hain."


def test_invented_moment_is_dropped():
    chat = fake_chat({"moments": [
        {"person": "Papa", "text": "Bought a new phone and is very happy", "type": "sweet",
         "when": None, "tense": "past", "quote": "Papa ne naya phone liya, bahut khush hain"},
        {"person": "Papa", "text": "Is going to Goa next month", "type": "follow_up",
         "when": "next month", "tense": "future", "quote": "Papa agle mahine Goa ja rahe hain"},
    ]})
    cards = notes.find_moments(NOTE_INVENTED, TODAY, PEOPLE, chat=chat)
    assert [c["text"] for c in cards] == ["Papa ne naya phone liya, bahut khush hain."]


# 5. Unclear person and unclear date: suggest, but ask the user.
NOTE_UNCLEAR = "Woh next week shaadi ke liye aa rahe hain, kal baat hui thi."


def test_unclear_person_and_date_are_flagged():
    chat = fake_chat({"moments": [
        {"person": None, "text": "Coming for a wedding next week", "type": "follow_up",
         "when": "next week", "tense": "future", "quote": "Woh next week shaadi ke liye aa rahe hain"},
    ]})
    [card] = notes.find_moments(NOTE_UNCLEAR, TODAY, PEOPLE, default_person_id=2, chat=chat)
    assert card["person_id"] == 2  # suggested from the page the note was recorded on
    assert card["person_unclear"] is True
    assert card["event_date"] is None
    assert card["date_unclear"] is True
    assert card["when_said"] == "next week"


# ---------- cards keep the words as they were said ----------

def test_card_shows_the_words_as_said_not_the_ai_wording():
    chat = fake_chat({"moments": [
        {"person": "Mummy", "text": "Saved the last laddoo for the user", "type": "sweet",
         "when": None, "tense": "past", "quote": "mummy ne mere liye last ladoo bachake rakha"},
    ]})
    [card] = notes.find_moments(NOTE_TWO, TODAY, PEOPLE, chat=chat)
    assert card["text"] == "Mummy ne mere liye last laddoo bachake rakha."


def test_call_dialogue_keeps_lines_without_speaker_labels():
    transcript = "Speaker 1: Kya hua?\nSpeaker 2: Papa ne dosa jala diya!\nSpeaker 1: Phir se?"
    said = notes.spoken_words("Papa ne dosa jala diya Phir se", transcript)
    assert said == "Papa ne dosa jala diya!\nPhir se?"


# ---------- robustness ----------

def test_code_fenced_json_is_read():
    reply = "```json\n" + json.dumps({"moments": [
        {"person": "Papa", "text": "Burnt the dosa", "type": "funny", "when": None,
         "tense": "past", "quote": "dosa jala diya"}]}) + "\n```"
    cards = notes.find_moments(NOTE_DEMO, TODAY, PEOPLE, chat=fake_chat(reply))
    assert len(cards) == 1


def test_bad_json_is_retried_once():
    good = {"moments": [{"person": "Papa", "text": "Burnt the dosa", "type": "funny",
                         "when": None, "tense": "past", "quote": "dosa jala diya"}]}
    chat = fake_chat("Sure! Here are the moments:", good)
    assert len(notes.find_moments(NOTE_DEMO, TODAY, PEOPLE, chat=chat)) == 1
    assert len(chat.calls) == 2


def test_bad_json_twice_is_a_clear_error():
    with pytest.raises(notes.ExtractionError):
        notes.find_moments(NOTE_DEMO, TODAY, PEOPLE, chat=fake_chat("not json", "still not json"))


def test_unknown_type_is_rejected_as_bad_reply():
    bad = {"moments": [{"person": "Papa", "text": "x", "type": "angry", "quote": "dosa"}]}
    with pytest.raises(notes.ExtractionError):
        notes.find_moments(NOTE_DEMO, TODAY, PEOPLE, chat=fake_chat(bad, bad))


def test_empty_transcript_makes_no_call():
    chat = fake_chat({"moments": []})
    assert notes.find_moments("   ", TODAY, PEOPLE, chat=chat) == []
    assert chat.calls == []


def test_no_moments_is_fine():
    assert notes.find_moments("Haan theek hai, bye.", TODAY, PEOPLE, chat=fake_chat({"moments": []})) == []


def test_quote_check_allows_small_transcription_differences():
    transcript = "Speaker 1: पापा ने आज फिर dosa जला दिया और paan को blame किया।"
    assert notes.quote_in_transcript("पापा ने आज फिर dosa जला दिया", transcript)
    assert notes.quote_in_transcript("dosa jala diya", "Papa ne dosa jala diyaa")
    assert not notes.quote_in_transcript("Papa Goa ja rahe hain", transcript)


def test_call_transcript_speaker_labels_are_ignored_in_quote_check():
    transcript = "Speaker 1: Kya hua?\nSpeaker 2: Papa ne dosa jala diya"
    assert notes.quote_in_transcript("Papa ne dosa jala diya", transcript)


# ---------- found with the real model (scripts/try_notes.py) ----------

def test_name_the_user_never_said_is_not_trusted():
    transcript = "Woh next week shaadi ke liye aa rahe hain. Kal unhone naya gaana gaaya."
    chat = fake_chat({"moments": [
        {"person": "Papa", "text": "Sang a new song", "type": "funny", "when": "kal",
         "tense": "past", "quote": "Kal unhone naya gaana gaaya"},
    ]})
    [card] = notes.find_moments(transcript, TODAY, PEOPLE, default_person_id=2, chat=chat)
    assert card["person_unclear"] is True
    assert card["person_said"] is None
    assert card["person_id"] == 2  # only a suggestion from the page; the user confirms


def test_hindi_script_name_counts_as_said():
    transcript = "पापा ने आज फिर dosa जला दिया"
    assert notes.person_mentioned("Papa", transcript)
    assert notes.person_mentioned("Dad", transcript)
    assert not notes.person_mentioned("Nani", transcript)
