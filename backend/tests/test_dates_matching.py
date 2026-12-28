"""Plain-code date and person matching. All names are invented."""

from datetime import date

import pytest

from app import dates
from app.dates import find_when, resolve_when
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
        ("Jan 5 at 4 pm", "future", date(2027, 1, 5)),
        ("kal 4 baje", "future", date(2026, 12, 27)),
        ("5th January 2028", None, date(2028, 1, 5)),
        ("January 5, 2028", None, date(2028, 1, 5)),
        ("12.01.2027", None, date(2027, 1, 12)),
        ("5 जनवरी को", "future", date(2027, 1, 5)),
        ("on the 15th", "future", date(2027, 1, 15)),
        ("agle hafte Monday ko", "future", date(2026, 12, 28)),
        ("Friday next week", "future", date(2027, 1, 1)),
        ("last week Friday", "past", date(2026, 12, 18)),
        ("in 2 weeks", "future", date(2027, 1, 9)),
        ("on Christmas", "past", date(2026, 12, 25)),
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


@pytest.mark.parametrize("sentence, expected", [
    ("Papa has an eye test on Jan 5 at 4 pm", date(2027, 1, 5)),
    ("Nani's trip is on 29 Dec, she is happy", date(2026, 12, 29)),
    ("Papa sang today", SAT),
    ("Nani visits on the 15th", date(2027, 1, 15)),
    ("Nani sat down", None),
    ("Takes it twice a day", None),
    ("She stayed two days", None),
    ("10-12 people came", None),
    ("It is on the 5th floor", None),
    ("Finish it before the 5 Jan", None),
    ("Every Sunday he cooks", None),
    ("Tuesday tak aayenge", None),
    ("From 5 Jan to 8 Jan", None),
    ("The trip is from 5 Jan", date(2027, 1, 5)),
    ("Either 5 Jan or 8 Jan", None),
])
def test_find_when_in_a_sentence(sentence, expected):
    assert find_when(sentence, SAT) == expected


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


def test_a_weekday_next_to_a_full_date_is_one_date():
    today = date(2026, 12, 28)
    for words in ("Sunday, 14th February 2027", "14 February 2027 (Sunday)", "Sunday 14/02/2027", "Sunday, Feb 14"):
        assert dates.resolve_when(words, today) == date(2027, 2, 14), words
    assert dates.find_when("Shaadi Sunday, 14th February 2027 ko hai", today) == date(2027, 2, 14)
    assert dates.find_when("Come on Sunday, 10-12 people", today) == date(2027, 1, 3)
