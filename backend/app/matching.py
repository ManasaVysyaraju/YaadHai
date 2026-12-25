"""Match the name the user said ("Papa", "Nani ji", "mummy") to a saved person.

Plain code only. Returns None when there is no match or more than one, so the
app can ask the user.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable, Optional

# Words that mean the same family member.
ALIASES = [
    {"papa", "dad", "daddy", "father", "pitaji", "pita", "abba", "appa", "nanna", "baba", "पापा", "पिताजी"},
    {"mom", "mum", "mummy", "mommy", "mother", "maa", "ma", "mata", "amma", "ammi", "aai", "मम्मी", "माँ", "मां"},
    {"nani", "nanima", "naniji", "नानी"},
    {"nana", "nanaji", "नाना"},
    {"dadi", "dadima", "dadiji", "दादी"},
    {"dada", "dadaji", "दादा"},
    {"bhai", "bhaiya", "brother", "bro", "भाई", "भैया"},
    {"didi", "sister", "behen", "dee", "दीदी", "बहन"},
]


def _strip_punctuation(text: str) -> str:
    """Replace punctuation and symbols with spaces, keeping letters and vowel signs (e.g. Hindi matras)."""
    return "".join(" " if unicodedata.category(ch)[0] in "PS" else ch for ch in text)


def _norm(text: str) -> str:
    text = text.strip().lower()
    text = re.sub(r"\b(ji|जी)\b", " ", text)
    text = _strip_punctuation(text)
    return re.sub(r"\s+", "", text)


def _group(word: str) -> Optional[int]:
    for i, group in enumerate(ALIASES):
        if word in group:
            return i
    return None


def match_person(said: Optional[str], people: Iterable[dict]) -> Optional[int]:
    """Return the id of the single saved person the name points to, else None."""
    if not said or not said.strip():
        return None
    people = list(people)
    key = _norm(said)
    if not key:
        return None

    # 1. Exact name match.
    hits = {p["id"] for p in people if _norm(p["name"]) == key}
    if len(hits) == 1:
        return hits.pop()
    if len(hits) > 1:
        return None

    # 2. Relation match, or the same family word ("dad" for "Papa").
    said_group = _group(key)
    hits = set()
    for p in people:
        for field in (p["name"], p.get("relation") or ""):
            f = _norm(field)
            if not f:
                continue
            if f == key or (said_group is not None and _group(f) == said_group):
                hits.add(p["id"])
    if len(hits) == 1:
        return hits.pop()
    return None


def spoken_forms(said: str) -> set[str]:
    """The name as said plus other words for the same family member ("papa" -> "dad", "पापा"...)."""
    key = _norm(said)
    if not key:
        return set()
    group = _group(key)
    return {key} | (ALIASES[group] if group is not None else set())
