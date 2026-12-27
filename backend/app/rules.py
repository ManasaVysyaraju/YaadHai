"""Nudge rules from PLAN.md, "When to nudge".

Plain code only: no AI, no database, no clock. Every function that depends on
the date takes `today` as an argument, so any day can be tested or demoed.

Weekdays use Python's numbering: 0 = Monday ... 6 = Sunday.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional

FOLLOW_UP = "follow_up"
FUNNY = "funny"
SWEET = "sweet"
SENSITIVE = "sensitive"
MOMENT_TYPES = (FOLLOW_UP, FUNNY, SWEET, SENSITIVE)

# Nudge results
CALLED = "called"
NOT_TODAY = "not_today"
IGNORED = "ignored"

REPEAT_AFTER_DAYS = 30  # funny / sweet moments are not reused within this many days
IGNORED_BEFORE_LONGER_GAP = 2

SIMPLE_QUESTIONS = (
    "What did you cook today?",
    "What did you do this evening?",
    "How is the weather there today?",
    "What are you watching these days?",
    "Who did you meet this week?",
)


@dataclass(frozen=True)
class Person:
    id: int
    name: str
    call_gap_days: int
    allowed_days: frozenset[int]
    last_call: Optional[date] = None
    snoozed_until: Optional[date] = None


@dataclass(frozen=True)
class Moment:
    id: int
    person_id: int
    type: str
    event_date: Optional[date] = None
    last_used: Optional[date] = None


@dataclass(frozen=True)
class SentNudge:
    person_id: int
    send_date: date
    result: Optional[str] = None


@dataclass(frozen=True)
class NudgeChoice:
    person_id: int
    moment_id: Optional[int]  # None means "ask a simple question"
    kind: str  # "follow_up", "moment" or "question"
    tone: str  # "warm", "playful" or "gentle"; never "playful" for sensitive
    question: Optional[str]
    offer_longer_gap: bool


class NoAllowedDays(ValueError):
    pass


def next_allowed_day(day: date, allowed_days: Iterable[int]) -> date:
    """The first day on or after `day` whose weekday is allowed."""
    allowed = set(allowed_days)
    if not allowed:
        raise NoAllowedDays("At least one day of the week must be allowed.")
    while day.weekday() not in allowed:
        day += timedelta(days=1)
    return day


def next_nudge_date(person: Person, today: date) -> date:
    """Last call + the chosen gap, moved to the next allowed day.

    A person who has never been called is due on the next allowed day from today.
    """
    if person.last_call is None:
        return next_allowed_day(today, person.allowed_days)
    return next_allowed_day(
        person.last_call + timedelta(days=person.call_gap_days), person.allowed_days
    )


def follow_up_date(event_date: date, allowed_days: Iterable[int]) -> date:
    """A dated follow-up is used the day after the event (or the next allowed day)."""
    return next_allowed_day(event_date + timedelta(days=1), allowed_days)


def snooze_until(today: date, allowed_days: Iterable[int]) -> date:
    """'Not today' moves the nudge to the next allowed day after today."""
    return next_allowed_day(today + timedelta(days=1), allowed_days)


def _is_single_use(moment: Moment) -> bool:
    return moment.type in (FOLLOW_UP, SENSITIVE)


def _usable(moment: Moment, allow_sensitive: bool) -> bool:
    if moment.type == SENSITIVE and not allow_sensitive:
        return False
    if _is_single_use(moment) and moment.last_used is not None:
        return False
    return True


def _dated_follow_ups(
    person: Person, moments: Iterable[Moment], allow_sensitive: bool
) -> list[tuple[date, Moment]]:
    """Unused dated follow-ups for this person, with the day each becomes due."""
    out = []
    for m in moments:
        if m.person_id != person.id or m.event_date is None:
            continue
        if not _is_single_use(m) or not _usable(m, allow_sensitive):
            continue
        out.append((follow_up_date(m.event_date, person.allowed_days), m))
    out.sort(key=lambda pair: (pair[0], pair[1].id))
    return out


def person_due_date(
    person: Person, moments: Iterable[Moment], today: date, allow_sensitive: bool = False
) -> date:
    """The day this person should next be nudged.

    The earlier of the regular gap and any pending dated follow-up, but never
    before a "Not today" snooze ends.
    """
    due = next_nudge_date(person, today)
    follow_ups = _dated_follow_ups(person, moments, allow_sensitive)
    if follow_ups:
        due = min(due, follow_ups[0][0])
    if person.snoozed_until is not None:
        due = max(due, next_allowed_day(person.snoozed_until, person.allowed_days))
    return due


@dataclass(frozen=True)
class PlannedCall:
    date: date
    overdue: bool  # True when the person was due before today
    moment_ids: tuple[int, ...]  # dated follow-ups to ask about on this call


def planned_calls(
    person: Person, moments: Iterable[Moment], today: date, allow_sensitive: bool = False
) -> list[PlannedCall]:
    """The person's next call, then a call after each later dated follow-up.

    An overdue call is planned for today. Follow-ups already due by the next
    call are asked about on that call.
    """
    due = person_due_date(person, moments, today, allow_sensitive)
    first = max(due, today)
    asks: dict[date, list[int]] = {first: []}
    for day, moment in _dated_follow_ups(person, moments, allow_sensitive):
        asks.setdefault(max(day, first), []).append(moment.id)
    return [
        PlannedCall(date=day, overdue=day == first and due < today, moment_ids=tuple(ids))
        for day, ids in sorted(asks.items())
    ]


def _tone(moment_type: Optional[str]) -> str:
    if moment_type == FUNNY:
        return "playful"
    if moment_type == SENSITIVE:
        return "gentle"
    return "warm"


def _pick_follow_up(
    person: Person, moments: Iterable[Moment], today: date, allow_sensitive: bool
) -> Optional[Moment]:
    """A dated follow-up whose day has come, else an unused undated one."""
    mine = [m for m in moments if m.person_id == person.id and _usable(m, allow_sensitive)]
    for due_day, m in _dated_follow_ups(person, mine, allow_sensitive):
        if due_day <= today:
            return m
    undated = [m for m in mine if _is_single_use(m) and m.event_date is None]
    return min(undated, key=lambda m: m.id, default=None)


def _pick_happy(person: Person, moments: Iterable[Moment], today: date) -> Optional[Moment]:
    """A funny or sweet moment not used in the last 30 days, least recently used first."""
    fresh = [
        m
        for m in moments
        if m.person_id == person.id
        and m.type in (FUNNY, SWEET)
        and (m.last_used is None or (today - m.last_used).days >= REPEAT_AFTER_DAYS)
    ]
    return min(fresh, key=lambda m: (m.last_used or date.min, m.id), default=None)


def _pick_moment(
    person: Person, moments: list[Moment], today: date, allow_sensitive: bool
) -> tuple[Optional[Moment], str]:
    """Choose which moment to use for this person. Returns (moment, kind)."""
    follow_up = _pick_follow_up(person, moments, today, allow_sensitive)
    if follow_up:
        dated_or_plain = follow_up.event_date is not None or follow_up.type == FOLLOW_UP
        return follow_up, "follow_up" if dated_or_plain else "moment"
    happy = _pick_happy(person, moments, today)
    if happy:
        return happy, "moment"
    return None, "question"


@dataclass(frozen=True)
class CallCard:
    follow_up_id: Optional[int]
    happy_id: Optional[int]
    question: str


def call_card(
    person: Person, moments: Iterable[Moment], today: date, allow_sensitive: bool = False
) -> CallCard:
    """What to talk about on a call: one follow-up, one happy memory and one easy question."""
    moments = list(moments)
    follow_up = _pick_follow_up(person, moments, today, allow_sensitive)
    happy = _pick_happy(person, moments, today)
    return CallCard(
        follow_up_id=follow_up.id if follow_up else None,
        happy_id=happy.id if happy else None,
        question=simple_question(today),
    )


def used_on_call(moment: Moment, day: date) -> bool:
    """Whether a call on `day` uses up a moment that was on screen.

    A check-up that has not happened yet still needs asking about afterwards.
    """
    if _is_single_use(moment) and moment.event_date is not None:
        return moment.event_date < day
    return True


def is_ignored(nudge: SentNudge, today: date) -> bool:
    """A nudge is ignored if marked so, or if it got no answer before today."""
    if nudge.result == IGNORED:
        return True
    return nudge.result is None and nudge.send_date < today


def should_offer_longer_gap(person_id: int, nudges: Iterable[SentNudge], today: date) -> bool:
    """True after the person's last two nudges were both ignored."""
    mine = sorted(
        (n for n in nudges if n.person_id == person_id and n.send_date <= today),
        key=lambda n: n.send_date,
    )
    last = mine[-IGNORED_BEFORE_LONGER_GAP:]
    return len(last) == IGNORED_BEFORE_LONGER_GAP and all(is_ignored(n, today) for n in last)


def simple_question(today: date) -> str:
    return SIMPLE_QUESTIONS[today.toordinal() % len(SIMPLE_QUESTIONS)]


def choose_nudge(
    today: date,
    people: Iterable[Person],
    moments: Iterable[Moment],
    nudges: Iterable[SentNudge],
    allow_sensitive: bool = False,
) -> Optional[NudgeChoice]:
    """Pick at most one nudge for `today` across all family members, or None."""
    people = list(people)
    moments = list(moments)
    nudges = list(nudges)

    # At most one nudge a day across all family members.
    if any(n.send_date == today for n in nudges):
        return None

    due = [p for p in people if person_due_date(p, moments, today, allow_sensitive) <= today]
    if not due:
        return None

    def has_due_follow_up(p: Person) -> bool:
        return any(d <= today for d, _ in _dated_follow_ups(p, moments, allow_sensitive))

    def priority(p: Person):
        # Dated follow-up first, then the person not called for longest
        # (never called counts as longest), then a stable order.
        return (
            0 if has_due_follow_up(p) else 1,
            p.last_call or date.min,
            p.id,
        )

    person = min(due, key=priority)
    moment, kind = _pick_moment(person, moments, today, allow_sensitive)
    return NudgeChoice(
        person_id=person.id,
        moment_id=moment.id if moment else None,
        kind=kind,
        tone=_tone(moment.type if moment else None),
        question=simple_question(today) if moment is None else None,
        offer_longer_gap=should_offer_longer_gap(person.id, nudges, today),
    )
