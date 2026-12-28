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
    "जनवरी": 1, "फरवरी": 2, "फ़रवरी": 2, "मार्च": 3, "अप्रैल": 4, "मई": 5, "जून": 6, "जुलाई": 7,
    "अगस्त": 8, "सितंबर": 9, "सितम्बर": 9, "अक्टूबर": 10, "नवंबर": 11, "नवम्बर": 11, "दिसंबर": 12, "दिसम्बर": 12,
}

FIXED_DAYS = {"christmas": (25, 12), "christmas eve": (24, 12), "new year's eve": (31, 12),
              "new year": (1, 1), "new year's": (1, 1), "new year's day": (1, 1), "new year day": (1, 1)}

TODAY_WORDS = {"today", "aaj", "aj", "आज", "tonight", "this evening", "this morning"}
TOMORROW_WORDS = {"tomorrow", "tmrw"}
YESTERDAY_WORDS = {"yesterday"}
KAL_WORDS = {"kal", "कल"}  # yesterday or tomorrow, decided by tense
PARSO_WORDS = {"parso", "parson", "parsoon", "परसों"}  # two days either way

NUMBER_WORDS = {
    "one": 1, "a": 1, "an": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3,
    "four": 4, "char": 4, "five": 5, "paanch": 5, "panch": 5, "six": 6, "chhe": 6,
    "seven": 7, "saat": 7, "eight": 8, "aath": 8, "nine": 9, "nau": 9, "ten": 10, "das": 10,
}


def _clean(phrase: str) -> str:
    text = phrase.strip().lower().replace("’", "'")
    text = re.sub(r"\b(at )?\d{1,2}([:.]\d{2})? ?(am|pm|a\.m\.?|p\.m\.?|baje|o'clock)(?!\w)", " ", text)
    text = re.sub(r"\bat \d{1,2}([:.]\d{2})?(?!\w)", " ", text)
    text = re.sub(r"[,.!?।]", " ", text)
    text = re.sub(r"\blast night\b", "yesterday", text)
    text = re.sub(r"\b(on|ko|wala|waala|wale|ke din|the|is|this|coming|next|last|pichle|agle|aane wale)\b", " ", text)
    # Time of day does not change the date: "kal raat", "aaj shaam", "tomorrow morning".
    text = re.sub(r"\b(raat|subah|shaam|sham|dopahar|morning|evening|night|afternoon|ko)\b", " ", text)
    text = re.sub(r"(रात|सुबह|शाम|दोपहर|को)", " ", text)
    return re.sub(r"\s+", " ", text).strip()


# Words that only point at a date together with another word: "last Tuesday", but not "last laddoo".
_POINTERS = {"last", "next", "this", "coming", "pichle", "agle", "the", "on", "ko"}


def names_no_time(phrase: str) -> bool:
    """True for a lone "last" or "next", which says nothing about when."""
    return set(re.findall(r"\w+", phrase.lower())) <= _POINTERS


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

    # "Monday next week", "agle hafte Monday": the week matters, so look before "next" is dropped.
    m = re.search(r"\b(next|agle|last|pichle) (?:week|hafte|hafta)\b", raw)
    if m:
        rest = _clean(raw.replace(m.group(), " "))
        if rest not in WEEKDAYS:
            return None
        monday = today - timedelta(days=today.weekday())
        weeks = 1 if m.group(1) in ("next", "agle") else -1
        return monday + timedelta(days=7 * weeks + WEEKDAYS[rest])

    if text in FIXED_DAYS:
        return _day_month(*FIXED_DAYS[text], today, tense)

    if text in WEEKDAYS:
        return _weekday(WEEKDAYS[text], today, tense)

    # "in 3 days", "3 din baad", "teen din mein", "2 days ago", "do din pehle"
    m = re.fullmatch(r"(?:in |after )?(\w+) (?:days?|din)(?: (?:later|baad|bad|mein|me|ago|pehle|pahle))?", text)
    if m and (m.group(1).isdigit() or m.group(1) in NUMBER_WORDS):
        n = int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)]
        if re.search(r"\b(ago|pehle|pahle)\b", text):
            return today - timedelta(days=n)
        return today + timedelta(days=n)

    # "in 2 weeks", "a week ago", "do hafte baad"
    m = re.fullmatch(r"(?:in |after )?(\w+) (?:weeks?|hafte|hafta) ?(later|baad|bad|mein|me|ago|pehle|pahle)?", text)
    if m and (m.group(1).isdigit() or m.group(1) in NUMBER_WORDS) and (m.group(2) or text.startswith(("in ", "after "))):
        n = 7 * (int(m.group(1)) if m.group(1).isdigit() else NUMBER_WORDS[m.group(1)])
        return today + timedelta(days=-n if m.group(2) in ("ago", "pehle", "pahle") else n)

    # "5 january 2027", "january 5 2027"
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? (?:of )?(\S+) (\d{4})", text)
    if m and m.group(2) in MONTHS:
        return _exact(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
    m = re.fullmatch(r"(\S+) (\d{1,2})(?:st|nd|rd|th)? (\d{4})", text)
    if m and m.group(1) in MONTHS:
        return _exact(int(m.group(3)), MONTHS[m.group(1)], int(m.group(2)))

    # "29 dec", "29th december", "29 tarikh", "29 tareekh", "dec 29", "29/12", "29-12"
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? (?:of )?(\S+)", text)
    if m and m.group(2) in MONTHS:
        return _day_month(int(m.group(1)), MONTHS[m.group(2)], today, tense)
    m = re.fullmatch(r"(\S+) (\d{1,2})(?:st|nd|rd|th)?", text)
    if m and m.group(1) in MONTHS:
        return _day_month(int(m.group(2)), MONTHS[m.group(1)], today, tense)
    m = re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)? (?:tarikh|tareekh|tariq|तारीख)", text) or re.fullmatch(r"(\d{1,2})(?:st|nd|rd|th)", text)
    if m:
        return _nearest_day_of_month(int(m.group(1)), today, tense)
    m = re.fullmatch(r"(\d{1,2})([/ -])(\d{1,2})\2(\d{4})", text)  # "12.01.2027" has lost its dots
    if m:
        return _exact(int(m.group(4)), int(m.group(3)), int(m.group(1)))
    m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2}))?", text)
    if m:
        day, month = int(m.group(1)), int(m.group(2))
        if m.group(3):
            return _exact(2000 + int(m.group(3)), month, day)
        return _day_month(day, month, today, tense)
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        return _exact(int(m.group(1)), int(m.group(2)), int(m.group(3)))

    # "Sunday, 14th February 2027": the full date decides, not the weekday next to it.
    words = re.sub(r"[()]", " ", text).split()
    rest = [w for w in words if w not in WEEKDAYS]
    if 0 < len(rest) < len(words) and any(w in MONTHS or re.search(r"\d{4}|/", w) for w in rest):
        return resolve_when(" ".join(rest), today, tense)

    return None  # unclear: "next week", "soon", "some day" ...


def _exact(year: int, month: int, day: int) -> Optional[date]:
    try:
        return date(year, month, day)
    except ValueError:
        return None


# In a whole sentence these are too easily something else: "Nani sat down", "twice a day".
_NOT_ALONE = {"mon", "tue", "tues", "wed", "thu", "thurs", "fri", "sat", "sun"} | set(FIXED_DAYS)
_NOT_THAT_DAY_BEFORE = {"before", "after", "until", "till", "by", "since", "every", "har"}
_NOT_THAT_DAY_AFTER = {"tak", "se", "baad", "pehle", "onwards"}
_MAX_PHRASE = 6


def dates_in(text: str, today: date, tense: Optional[str] = None) -> list[tuple[date, int, int]]:
    """Every clear date phrase in a sentence, as (date, start, end)."""
    words = [(m.group().strip(",.!?;:।\"“”()").lower(), m.start(), m.end()) for m in re.finditer(r"\S+", text)]
    found, used = [], set()
    for size in range(_MAX_PHRASE, 0, -1):
        for i in range(len(words) - size + 1):
            span = range(i, i + size)
            if used & set(span):
                continue
            phrase = " ".join(words[k][0] for k in span)
            before = words[i - 1][0] if i else ""
            after = words[i + size][0] if i + size < len(words) else ""
            day = resolve_when(phrase, today, tense)
            if day is None or not _surely_a_date(phrase, after):
                continue
            used |= set(span)
            two_after = words[i + size + 1][0] if i + size + 1 < len(words) else ""
            limits = after in _NOT_THAT_DAY_AFTER or (after == "ke" and two_after in _NOT_THAT_DAY_AFTER)
            if before in _NOT_THAT_DAY_BEFORE or limits:
                continue  # "before Tuesday" is not Tuesday
            found.append((day, words[i][1], words[i + size - 1][2]))
    return found


def _surely_a_date(phrase: str, after: str) -> bool:
    text = _clean(phrase)
    if text in _NOT_ALONE:
        return False
    if re.fullmatch(r"\d{1,2}-\d{1,2}", text):  # "10-12 people"
        return False
    if re.fullmatch(r"\d{1,2}(st|nd|rd|th)", text):  # "on the 15th", but not "on the 5th floor"
        return phrase.startswith("on ") and after in {"", "at", "and", "for", "with", "to", "in", "ko"}
    if re.search(r"\b(days?|din)$", text):  # "stayed two days" is a length of time
        return phrase.startswith(("in ", "after "))
    return True


def find_when(text: str, today: date, tense: Optional[str] = None) -> Optional[date]:
    """The one date a sentence mentions. None if there is no date, or more than one."""
    days = {day for day, _start, _end in dates_in(text, today, tense)}
    return days.pop() if len(days) == 1 else None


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
