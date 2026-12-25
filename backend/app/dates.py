"""Turn the words someone said about a date into a real date, with plain code.

The AI only copies the date words the user said ("Tuesday", "kal", "29 tarikh")
and says whether the event is in the past or the future. This module decides
the actual date. When the words are unclear, it returns None so the app can ask.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Optional

PAST = "past"
FUTURE = "future"

WEEKDAYS = {
    # English
    "monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2,
    "thursday": 3, "thu": 3, "thurs": 3, "friday": 4, "fri": 4, "saturday": 5, "sat": 5,
    "sunday": 6, "sun": 6,
    # Hindi in English letters
    "somvar": 0, "somwar": 0, "mangalvar": 1, "mangalwar": 1, "budhvar": 2, "budhwar": 2,
    "guruvar": 3, "guruwar": 3, "brihaspativar": 3, "veervar": 3, "shukravar": 4,
    "shukrawar": 4, "shanivar": 5, "shaniwar": 5, "ravivar": 6, "raviwar": 6, "itvar": 6,
    "itwar": 6,
    # Devanagari
    "सोमवार": 0, "मंगलवार": 1, "बुधवार": 2, "गुरुवार": 3, "बृहस्पतिवार": 3,
    "शुक्रवार": 4, "शनिवार": 5, "रविवार": 6, "इतवार": 6,
}

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4,
    "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8,
    "august": 8, "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10,
    "nov": 11, "november": 11, "dec": 12, "december": 12,
}

TODAY_WORDS = {"today", "aaj", "aj", "आज", "tonight", "this evening", "this morning"}
TOMORROW_WORDS = {"tomorrow", "tmrw"}
YESTERDAY_WORDS = {"yesterday"}
KAL_WORDS = {"kal", "कल"}  # yesterday or tomorrow, decided by tense
PARSO_WORDS = {"parso", "parson", "parsoon", "परसों"}  # two days either way

NUMBER_WORDS = {
    "one": 1, "a": 1, "an": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3,
    "four": 4, "char": 4, "five": 5, "paanch": 5, "panch": 5, "six": 6, "chhe": 6,
    "seven": 7, "saat": 7,
}


def _clean(phrase: str) -> str:
    text = phrase.strip().lower()
    text = re.sub(r"[,.!?।]", " ", text)
    text = re.sub(r"\blast night\b", "yesterday", text)
    text = re.sub(r"\b(on|ko|wala|waala|wale|ke din|the|is|this|coming|next|last|pichle|agle|aane wale)\b", " ", text)
    # Time of day does not change the date: "kal raat", "aaj shaam", "tomorrow morning".
    text = re.sub(r"\b(raat|subah|shaam|sham|dopahar|morning|evening|night|afternoon|ko)\b", " ", text)
    text = re.sub(r"(रात|सुबह|शाम|दोपहर|को)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def _weekday(day_index: int, today: date, tense: Optional[str]) -> date:
    if tense == PAST:
        back = (today.weekday() - day_index) % 7 or 7
        return today - timedelta(days=back)
    ahead = (day_index - today.weekday()) % 7 or 7
    return today + timedelta(days=ahead)


def _day_month(day: int, month: int, today: date, tense: Optional[str]) -> Optional[date]:
    """Pick the year so the date is on the right side of today."""
    candidates = []
    for year in (today.year - 1, today.year, today.year + 1):
        try:
            candidates.append(date(year, month, day))
        except ValueError:
            continue
    if not candidates:
        return None
    if tense == PAST:
        past = [d for d in candidates if d <= today]
        return max(past) if past else None
    future = [d for d in candidates if d >= today]
    return min(future) if future else None


def resolve_when(phrase: Optional[str], today: date, tense: Optional[str] = None) -> Optional[date]:
    """Return the date the words point to, or None if they are missing or unclear."""
    if not phrase or not phrase.strip():
        return None
    raw = phrase.strip().lower()
    text = _clean(phrase)

    if text in TODAY_WORDS or raw in TODAY_WORDS:
        return today
    if text in TOMORROW_WORDS:
        return today + timedelta(days=1)
    if text in YESTERDAY_WORDS:
        return today - timedelta(days=1)
    if text in KAL_WORDS:
        if tense == FUTURE:
            return today + timedelta(days=1)
        if tense == PAST:
            return today - timedelta(days=1)
        return None
    if text in PARSO_WORDS:
        if tense == FUTURE:
            return today + timedelta(days=2)
        if tense == PAST:
            return today - timedelta(days=2)
        return None
    if text == "day after tomorrow":
        return today + timedelta(days=2)
    if text == "day before yesterday":
        return today - timedelta(days=2)

    if text in WEEKDAYS:
        return _weekday(WEEKDAYS[text], today, tense)

    # "in 3 days", "3 din baad", "teen din mein", "2 days ago", "do din pehle"
    m = re.fullmatch(r"(?:in |after )?(\w+) (?:days?|din)(?: (?:later|baad|bad|mein|me|ago|pehle|pahle))?", text)
    if m and (m.group(1).isdigit() or m.group(1) in NUMBER_WORDS):
        n = int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]
        if re.search(r"\b(ago|pehle|pahle)\b", text):
            return today - timedelta(days=n)
        return today + timedelta(days=n)

    # "29 dec", "29th december", "29 tarikh", "29 tareekh", "dec 29", "29/12", "29-12"
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? (?:of )?([a-z]+)", text)
    if m and m.group(2) in MONTHS:
        return _day_month(int(m.group(1)), MONTHS[m.group(2)], today, tense)
    m = re.fullmatch(r"([a-z]+) (\d{1,2})(?:st|nd|rd|th)?", text)
    if m and m.group(1) in MONTHS:
        return _day_month(int(m.group(2)), MONTHS[m.group(1)], today, tense)
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? (?:tarikh|tareekh|tariq|तारीख)", text)
    if m:
        return _nearest_day_of_month(int(m.group(1)), today, tense)
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?", text)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        if m.group(3):
            year = int(m.group(3))
            year = year + 2000 if year < 100 else year
            try:
                return date(year, month, day)
            except ValueError:
                return None
        return _day_month(day, month, today, tense)
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", raw)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None

    return None  # unclear: "next week", "soon", "some day" ...


def _nearest_day_of_month(day: int, today: date, tense: Optional[str]) -> Optional[date]:
    """'29 tarikh': the 29th of this month or the next (or previous, for the past)."""
    months = []
    y, m = today.year, today.month
    for shift in (-1, 0, 1):
        mm = m + shift
        yy = y + (mm - 1) // 12
        mm = (mm - 1) % 12 + 1
        try:
            months.append(date(yy, mm, day))
        except ValueError:
            continue
    if tense == PAST:
        past = [d for d in months if d <= today]
        return max(past) if past else None
    future = [d for d in months if d >= today]
    return min(future) if future else None
