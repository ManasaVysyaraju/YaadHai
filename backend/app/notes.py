"""Turn what the user said into draft moment cards.

Sarvam 105B only finds the moments. Plain code then:
  - drops any card whose quote is not in the transcript (no invented facts),
  - words the card with the transcript itself, so it reads as it was said,
  - matches the person to a saved person (or asks the user),
  - turns the date words into a date (or asks the user),
  - marks clearly sad or worrying moments as sensitive.
Sarvam Prism then checks each card again, and can only make a card sensitive.
Nothing here is saved; the user approves each card first.
"""

from __future__ import annotations

import difflib
import json
import re
from datetime import date
import unicodedata
from typing import Callable, Literal, Optional

from pydantic import BaseModel, Field, ValidationError, field_validator

from . import sarvam
from .dates import find_when, names_no_time, resolve_when
from .matching import match_person, spoken_forms

MAX_CARDS = 8
MIN_QUOTE_MATCH = 0.8
SENSITIVE_CHANCE = 0.5  # low on purpose: a joke about a sad moment is the worse mistake

SYSTEM_PROMPT = """You find small family moments in what a user said about their family, \
usually after a phone call home. The text can mix Hindi, English and other Indian languages.

Return ONLY a JSON object, no other text:
{"moments": [{"person": ..., "text": ..., "type": ..., "when": ..., "tense": ..., "quote": ...}]}

Rules:
- Use only facts that were said. Never add details, reasons, feelings or names that were not said.
- One moment per separate event or detail. Skip greetings, filler and small talk with no detail.
- person: the family member the moment is about, written as the user said it (for example "Papa", "Nani"). Use null if it is not clear who it is about.
- text: a short note, at most 15 words, in simple English, about that person. Keep Indian words such as dosa or laddoo.
- type: one of
    "follow_up"  a future event or plan worth asking about later, such as a check-up, exam, trip or function
    "funny"      something amusing
    "sweet"      something warm or loving
    "sensitive"  illness, hospital stays, surgery, money trouble, a fight, a death, or anything sad or worrying
  A routine appointment such as an eye check-up is "follow_up". If a moment is sad or worrying, always use "sensitive".
- when: the exact words the user said for when the event happens or happened, copied as said and written in English letters (for example "Tuesday", "kal", "29 tarikh", "next week"). Use null if no time was said. Never work out a date yourself.
- tense: "future" if the event has not happened yet, "past" if it already happened, otherwise "unknown".
- quote: copy the exact words from the transcript that this moment comes from, unchanged and in the same script. This is shown on the card, so copy the whole sentence, or the whole part of it about this moment, and nothing about other moments.

If there is nothing worth saving, return {"moments": []}."""

# A safety net on top of the AI's label: these always make a card sensitive.
SENSITIVE_WORDS = [
    r"died", r"death", r"passed away", r"funeral", r"cancer", r"surgery", r"operation",
    r"admit(?!\s+(card|one|two)\b)", r"bharti", r"\bicu\b", r"accident", r"\bloan\b", r"\bdebt\b", r"\bfight\b", r"\bfought\b",
    r"divorce", r"jhagda", r"jhagra", r"\bmaut\b", r"guzar", r"karz", r"udhaar", r"udhar",
    r"गुज़र", r"गुजर", r"मौत", r"झगड़ा", r"कर्ज", r"ऑपरेशन", r"एक्सीडेंट", r"अस्पताल में भर्ती",
]


class ExtractionError(sarvam.SarvamError):
    pass


class _Draft(BaseModel):
    person: Optional[str] = None
    text: str = Field(min_length=1, max_length=300)
    type: Literal["follow_up", "funny", "sweet", "sensitive"]
    when: Optional[str] = None
    tense: Optional[Literal["future", "past", "unknown"]] = None
    quote: str = Field(min_length=1)

    @field_validator("person", "when", mode="before")
    @classmethod
    def blank_to_none(cls, v):
        if v is None:
            return None
        v = str(v).strip()
        return None if v.lower() in ("", "null", "none", "unknown") else v

    @field_validator("tense", mode="before")
    @classmethod
    def tense_default(cls, v):
        return v if v in ("future", "past", "unknown") else None


class _Extraction(BaseModel):
    moments: list[_Draft]


def _strip_punctuation(text: str) -> str:
    """Replace punctuation and symbols with spaces, keeping letters and vowel signs (e.g. Hindi matras)."""
    return "".join(" " if unicodedata.category(ch)[0] in "PS" else ch for ch in text)


def _normalize(text: str) -> str:
    text = text.lower()
    text = re.sub(r"speaker \d+\s*:", " ", text)
    text = _strip_punctuation(text)
    return re.sub(r"\s+", " ", text).strip()


def spoken_words(quote: str, transcript: str) -> Optional[str]:
    """The part of the transcript the quote comes from, exactly as said. None if it was not said."""
    q = _normalize(quote)
    if not q:
        return None
    # Blank out speaker labels without moving anything, so positions still fit the transcript.
    source = re.sub(r"(?i)speaker \d+\s*:", lambda m: " " * len(m.group()), transcript)
    words = [
        (word, m.start(), m.end())
        for m in re.finditer(r"\S+", source)
        for word in _normalize(m.group()).split()
    ]
    n = len(q.split())
    best, span = 0.0, None
    for size in (n, n - 1, n + 1):
        if size < 1:
            continue
        for i in range(len(words) - size + 1):
            window = " ".join(w for w, _, _ in words[i : i + size])
            matcher = difflib.SequenceMatcher(None, q, window)
            needed = max(best, MIN_QUOTE_MATCH)
            if matcher.real_quick_ratio() < needed or matcher.quick_ratio() < needed:
                continue
            ratio = matcher.ratio()
            if ratio >= MIN_QUOTE_MATCH and ratio > best:
                best, span = ratio, (words[i][1], words[i + size - 1][2])
        if best == 1.0:
            break
    if span is None:
        return None
    lines = (" ".join(line.split()) for line in source[span[0] : span[1]].splitlines())
    return "\n".join(line for line in lines if line)


def quote_in_transcript(quote: str, transcript: str) -> bool:
    """True if the quote (or something very close to it) is in the transcript."""
    return spoken_words(quote, transcript) is not None


def person_mentioned(said: str, transcript: str) -> bool:
    """True if the name (or another word for the same family member) is in the transcript."""
    words = set(_normalize(transcript).split())
    joined = " " + _normalize(transcript).replace(" ", "") + " "
    for form in spoken_forms(said):
        if form in words or (len(form) >= 4 and form in joined):
            return True
    return False


def looks_sensitive(*texts: str) -> bool:
    joined = " ".join(t for t in texts if t).lower()
    return any(re.search(p, joined) for p in SENSITIVE_WORDS)


def mark_sensitive(cards: list[dict], decide: Optional[Callable] = None) -> None:
    """Second opinion from Sarvam Prism. It never turns a sensitive card into another type."""
    decide = decide or sarvam.decide
    check = {f"m{i}": c["text"] for i, c in enumerate(cards) if c["type"] != "sensitive"}
    if not check:
        return
    questions = {
        key: f'Is moment {key} ("{text}") sad or worrying, such as illness, injury, money trouble, '
        "job loss, a fight, a break-up or a death? A routine check-up or buying everyday medicines is not."
        for key, text in check.items()
    }
    try:
        chances = decide({"moments": check}, questions)
    except sarvam.SarvamError:
        return  # the AI's label and the word list still apply, and the user reviews every card
    for i, card in enumerate(cards):
        if chances.get(f"m{i}", 0) >= SENSITIVE_CHANCE:
            card["type"] = "sensitive"


def _parse(raw: str) -> _Extraction:
    text = raw.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end == -1:
        raise ValueError("no JSON object")
    return _Extraction.model_validate(json.loads(text[start : end + 1]))


def _user_message(transcript: str, today: date, people: list[dict]) -> str:
    names = ", ".join(
        f"{p['name']} ({p['relation']})" if p.get("relation") else p["name"] for p in people
    ) or "none yet"
    return (
        f"Today is {today.strftime('%A, %d %B %Y')}.\n"
        f"Saved family members: {names}.\n\n"
        f"What the user said:\n<<<\n{transcript}\n>>>"
    )


def find_moments(
    transcript: str,
    today: date,
    people: list[dict],
    default_person_id: Optional[int] = None,
    chat: Optional[Callable[[list[dict]], str]] = None,
) -> list[dict]:
    """Return draft cards for the user to approve. Saves nothing."""
    chat = chat or sarvam.chat
    if not transcript.strip():
        return []

    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": _user_message(transcript[:30000], today, people)},
    ]
    extraction = None
    for _attempt in range(2):  # one retry if the reply is not valid JSON
        try:
            extraction = _parse(chat(messages))
            break
        except (ValueError, ValidationError):
            continue
    if extraction is None:
        raise ExtractionError("Sarvam's answer could not be turned into cards. Please try again.")

    known_ids = {p["id"] for p in people}
    cards = []
    for d in extraction.moments:
        said = spoken_words(d.quote, transcript)
        if said is None:
            continue  # not backed by what the user said

        if d.person and not person_mentioned(d.person, transcript):
            d.person = None  # the AI guessed a name the user never said: ask instead

        person_id = match_person(d.person, people)
        person_unclear = person_id is None
        if person_id is None and default_person_id in known_ids and d.person is None:
            person_id = default_person_id  # a suggestion; the user still confirms

        if d.when and transcript.isascii() and not quote_in_transcript(d.when, transcript):
            d.when = None  # the AI guessed a date the user never said
        if d.when and names_no_time(d.when):
            d.when = None  # "the last laddoo" is not a date
        event_date = resolve_when(d.when, today, d.tense) or find_when(said, today, d.tense)
        moment_type = d.type
        if moment_type != "sensitive" and looks_sensitive(d.text, said):
            moment_type = "sensitive"

        cards.append(
            {
                "person_id": person_id,
                "person_said": d.person,
                "person_unclear": person_unclear,
                "text": said[:500],  # the most a saved card can hold
                "type": moment_type,
                "event_date": event_date.isoformat() if event_date else None,
                "when_said": d.when,
                "date_unclear": d.when is not None and event_date is None,
                "quote": said,
            }
        )
        if len(cards) >= MAX_CARDS:
            break
    mark_sensitive(cards)
    return cards
