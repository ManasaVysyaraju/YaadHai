"""Plain-code date and person matching. All names are invented."""

from datetime import date

import pytest

from app.dates import resolve_when
from app.matching import match_person

SAT = date(2026, 12, 26)  # Saturday


@pytest.mark.parametrize(
    "said, tense, expected",
    [
        ("Tuesday", "future", date(2026, 12, 29)),
        ("on Tuesday", None, date(2026, 12, 29)),
        ("next Tuesday", "future", date(2026, 12, 29)),
        ("mangalvar", "future", date(2026, 12, 29)),
        ("मंगलवार", "future", date(2026, 12, 29)),
        ("Monday", "past", date(2026, 12, 21)),
        ("Saturday", "future", date(2027, 1, 2)),  # same weekday means next week
        ("today", None, SAT),
        ("aaj", "past", SAT),
        ("tomorrow", None, date(2026, 12, 27)),
        ("yesterday", None, date(2026, 12, 25)),
        ("kal", "future", date(2026, 12, 27)),
        ("kal", "past", date(2026, 12, 25)),
        ("parso", "future", date(2026, 12, 28)),
        ("29 tarikh", "future", date(2026, 12, 29)),
        ("5 tarikh", "future", date(2027, 1, 5)),
        ("29 Dec", "future", date(2026, 12, 29)),
        ("December 29th", None, date(2026, 12, 29)),
        ("5 jan", "future", date(2027, 1, 5)),
        ("20 dec", "past", date(2026, 12, 20)),
        ("29/12", "future", date(2026, 12, 29)),
        ("in 3 days", None, date(2026, 12, 29)),
        ("3 din baad", "future", date(2026, 12, 29)),
        ("teen din mein", "future", date(2026, 12, 29)),
        ("2 days ago", "past", date(2026, 12, 24)),
    ],
)
def test_resolve_when(said, tense, expected):
    assert resolve_when(said, SAT, tense) == expected


@pytest.mark.parametrize("said, tense", [
    ("kal", None),            # yesterday or tomorrow? ask the user
    ("kal", "unknown"),
    ("next week", "future"),
    ("soon", "future"),
    ("some day", None),
    ("31 feb", "future"),
    ("", None),
    (None, None),
])
def test_unclear_dates_return_none(said, tense):
    assert resolve_when(said, SAT, tense) is None


PEOPLE = [
    {"id": 1, "name": "Papa", "relation": "Father"},
    {"id": 2, "name": "Nani", "relation": "Grandmother"},
    {"id": 3, "name": "Meena", "relation": "Mom"},
]


@pytest.mark.parametrize("said, expected", [
    ("Papa", 1),
    ("papa ji", 1),
    ("Dad", 1),
    ("father", 1),
    ("पापा", 1),
    ("Nani", 2),
    ("Nani ji", 2),
    ("Meena", 3),
    ("Mummy", 3),
    ("maa", 3),
])
def test_match_person(said, expected):
    assert match_person(said, PEOPLE) == expected


@pytest.mark.parametrize("said", ["Bhaiya", "Rohan", "", None, "they"])
def test_unknown_person_is_none(said):
    assert match_person(said, PEOPLE) is None


def test_two_matches_is_unclear():
    people = PEOPLE + [{"id": 4, "name": "Daddy", "relation": ""}]
    assert match_person("dad", people) is None


@pytest.mark.parametrize("said, tense, expected", [
    ("kal raat", "past", date(2026, 12, 25)),
    ("kal subah", "future", date(2026, 12, 27)),
    ("aaj shaam", None, SAT),
    ("last night", None, date(2026, 12, 25)),
    ("tomorrow morning", None, date(2026, 12, 27)),
    ("Tuesday ko", "future", date(2026, 12, 29)),
])
def test_time_of_day_words_are_ignored(said, tense, expected):
    assert resolve_when(said, SAT, tense) == expected
