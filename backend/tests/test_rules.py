"""Tests for every example and rule in PLAN.md, "When to nudge".

All names are invented. Dates are passed in, never read from the clock.
"""

from datetime import date

import pytest

from app import rules
from app.rules import Moment, Person, SentNudge

MON, TUE, WED, THU, FRI, SAT, SUN = range(7)
EVERY_DAY = frozenset(range(7))
NO_THURSDAY = EVERY_DAY - {THU}


def papa(**kw) -> Person:
    base = dict(id=1, name="Papa", call_gap_days=3, allowed_days=EVERY_DAY, last_call=date(2026, 12, 28))
    base.update(kw)
    return Person(**base)


def nani(**kw) -> Person:
    base = dict(id=2, name="Nani", call_gap_days=7, allowed_days=EVERY_DAY, last_call=date(2026, 12, 27))
    base.update(kw)
    return Person(**base)


# ---------- the three examples from the plan ----------

def test_example_every_3_days_from_monday_is_thursday():
    assert date(2026, 12, 28).weekday() == MON
    assert rules.next_nudge_date(papa(), today=date(2026, 12, 28)) == date(2026, 12, 31)
    assert date(2026, 12, 31).weekday() == THU


def test_example_thursdays_off_moves_to_friday_jan_1():
    p = papa(allowed_days=NO_THURSDAY)
    assert rules.next_nudge_date(p, today=date(2026, 12, 28)) == date(2027, 1, 1)


def test_example_checkup_on_tuesday_gives_wednesday_follow_up():
    assert rules.follow_up_date(date(2026, 12, 29), EVERY_DAY) == date(2026, 12, 30)


def test_example_checkup_makes_nani_due_wednesday_and_picks_that_moment():
    checkup = Moment(id=10, person_id=2, type=rules.FOLLOW_UP, event_date=date(2026, 12, 29))
    n = nani()  # regular nudge would be Jan 3
    assert rules.person_due_date(n, [checkup], date(2026, 12, 28)) == date(2026, 12, 30)

    assert rules.choose_nudge(date(2026, 12, 29), [n], [checkup], []) is None
    choice = rules.choose_nudge(date(2026, 12, 30), [n], [checkup], [])
    assert choice.person_id == 2
    assert choice.moment_id == 10
    assert choice.kind == "follow_up"


# ---------- next allowed day ----------

def test_next_allowed_day_keeps_an_allowed_day():
    assert rules.next_allowed_day(date(2026, 12, 31), EVERY_DAY) == date(2026, 12, 31)


def test_next_allowed_day_skips_several_off_days():
    weekends_only = {SAT, SUN}
    assert rules.next_allowed_day(date(2026, 12, 28), weekends_only) == date(2027, 1, 2)


def test_no_allowed_days_is_an_error():
    with pytest.raises(rules.NoAllowedDays):
        rules.next_allowed_day(date(2026, 12, 28), set())


def test_never_called_is_due_today():
    p = papa(last_call=None)
    assert rules.next_nudge_date(p, today=date(2026, 12, 30)) == date(2026, 12, 30)


def test_follow_up_respects_off_days():
    no_wednesday = EVERY_DAY - {WED}
    assert rules.follow_up_date(date(2026, 12, 29), no_wednesday) == date(2026, 12, 31)


# ---------- at most one nudge a day ----------

def test_at_most_one_nudge_a_day_across_people():
    today = date(2026, 12, 31)
    people = [papa(), nani(last_call=date(2026, 12, 1))]
    first = rules.choose_nudge(today, people, [], [])
    assert first is not None
    sent = [SentNudge(first.person_id, today)]
    assert rules.choose_nudge(today, people, [], sent) is None


def test_nothing_due_means_no_nudge():
    assert rules.choose_nudge(date(2026, 12, 29), [papa()], [], []) is None


def test_overdue_person_is_still_due():
    assert rules.choose_nudge(date(2027, 1, 5), [papa()], [], []).person_id == 1


# ---------- priority when several are due ----------

def test_dated_follow_up_goes_first():
    today = date(2026, 12, 31)
    long_ago = papa(last_call=date(2026, 12, 1))  # not called for longest
    checkup = Moment(id=10, person_id=2, type=rules.FOLLOW_UP, event_date=date(2026, 12, 30))
    choice = rules.choose_nudge(today, [long_ago, nani()], [checkup], [])
    assert choice.person_id == 2
    assert choice.moment_id == 10


def test_then_person_not_called_for_longest():
    today = date(2027, 1, 10)
    people = [papa(last_call=date(2026, 12, 28)), nani(last_call=date(2026, 12, 20))]
    assert rules.choose_nudge(today, people, [], []).person_id == 2


def test_never_called_counts_as_longest():
    today = date(2027, 1, 10)
    people = [papa(last_call=date(2026, 12, 1)), nani(last_call=None)]
    assert rules.choose_nudge(today, people, [], []).person_id == 2


# ---------- "Not today" ----------

def test_not_today_moves_to_next_allowed_day():
    assert rules.snooze_until(date(2026, 12, 30), NO_THURSDAY) == date(2027, 1, 1)


def test_snoozed_person_is_not_due_until_snooze_ends():
    p = papa(snoozed_until=date(2027, 1, 1))
    assert rules.person_due_date(p, [], date(2026, 12, 31)) == date(2027, 1, 1)
    assert rules.choose_nudge(date(2026, 12, 31), [p], [], []) is None
    assert rules.choose_nudge(date(2027, 1, 1), [p], [], []).person_id == 1


def test_snooze_lets_another_due_person_be_nudged():
    today = date(2026, 12, 31)
    snoozed = papa(snoozed_until=date(2027, 1, 1))
    other = nani(last_call=date(2026, 12, 20))
    assert rules.choose_nudge(today, [snoozed, other], [], []).person_id == 2


# ---------- two ignored nudges ----------

def test_two_ignored_nudges_offer_longer_gap():
    today = date(2027, 1, 5)
    nudges = [SentNudge(1, date(2026, 12, 31)), SentNudge(1, date(2027, 1, 3), rules.IGNORED)]
    assert rules.choose_nudge(today, [papa()], [], nudges).offer_longer_gap is True


def test_one_ignored_nudge_does_not_offer_longer_gap():
    today = date(2027, 1, 5)
    nudges = [SentNudge(1, date(2026, 12, 31), rules.CALLED), SentNudge(1, date(2027, 1, 3))]
    assert rules.choose_nudge(today, [papa()], [], nudges).offer_longer_gap is False


def test_not_today_is_not_ignoring():
    today = date(2027, 1, 5)
    nudges = [SentNudge(1, date(2026, 12, 31), rules.NOT_TODAY), SentNudge(1, date(2027, 1, 3))]
    assert rules.should_offer_longer_gap(1, nudges, today) is False


def test_todays_unanswered_nudge_is_not_yet_ignored():
    nudge = SentNudge(1, date(2027, 1, 5))
    assert rules.is_ignored(nudge, date(2027, 1, 5)) is False
    assert rules.is_ignored(nudge, date(2027, 1, 6)) is True


# ---------- no repeat within 30 days ----------

def test_funny_moment_not_repeated_within_30_days():
    today = date(2027, 1, 20)
    dosa = Moment(id=5, person_id=1, type=rules.FUNNY, last_used=date(2026, 12, 31))  # 20 days ago
    choice = rules.choose_nudge(today, [papa()], [dosa], [])
    assert choice.moment_id is None
    assert choice.kind == "question"


def test_sweet_moment_comes_back_after_30_days():
    today = date(2027, 1, 30)
    laddoo = Moment(id=6, person_id=1, type=rules.SWEET, last_used=date(2026, 12, 31))  # 30 days ago
    choice = rules.choose_nudge(today, [papa()], [laddoo], [])
    assert choice.moment_id == 6
    assert choice.tone == "warm"


def test_least_recently_used_moment_first():
    today = date(2027, 3, 1)
    older = Moment(id=7, person_id=1, type=rules.FUNNY, last_used=date(2026, 12, 1))
    newer = Moment(id=8, person_id=1, type=rules.SWEET, last_used=date(2027, 1, 1))
    unused = Moment(id=9, person_id=1, type=rules.FUNNY)
    assert rules.choose_nudge(today, [papa()], [newer, older, unused], []).moment_id == 9
    assert rules.choose_nudge(today, [papa()], [newer, older], []).moment_id == 7


def test_follow_up_used_only_once():
    today = date(2026, 12, 31)
    used = Moment(id=10, person_id=1, type=rules.FOLLOW_UP, event_date=date(2026, 12, 29),
                  last_used=date(2026, 12, 30))
    assert rules.choose_nudge(today, [papa()], [used], []).moment_id is None


def test_follow_up_before_funny_moment():
    today = date(2026, 12, 31)
    dosa = Moment(id=5, person_id=1, type=rules.FUNNY)
    note = Moment(id=11, person_id=1, type=rules.FOLLOW_UP)  # undated follow-up
    choice = rules.choose_nudge(today, [papa()], [dosa, note], [])
    assert choice.moment_id == 11
    assert choice.kind == "follow_up"


def test_funny_moment_gets_playful_tone():
    dosa = Moment(id=5, person_id=1, type=rules.FUNNY)
    assert rules.choose_nudge(date(2026, 12, 31), [papa()], [dosa], []).tone == "playful"


def test_moments_of_other_people_are_not_used():
    nanis = Moment(id=5, person_id=2, type=rules.FUNNY)
    choice = rules.choose_nudge(date(2026, 12, 31), [papa()], [nanis], [])
    assert choice.moment_id is None


# ---------- no moment saved ----------

def test_no_moment_asks_a_simple_question():
    choice = rules.choose_nudge(date(2026, 12, 31), [papa()], [], [])
    assert choice.kind == "question"
    assert choice.moment_id is None
    assert choice.question in rules.SIMPLE_QUESTIONS


# ---------- sensitive moments ----------

def test_sensitive_moment_skipped_by_default():
    hospital = Moment(id=12, person_id=1, type=rules.SENSITIVE, event_date=date(2026, 12, 29))
    assert rules.person_due_date(papa(), [hospital], date(2026, 12, 28)) == date(2026, 12, 31)
    choice = rules.choose_nudge(date(2026, 12, 31), [papa()], [hospital], [])
    assert choice.moment_id is None


def test_sensitive_moment_used_only_when_turned_on_and_never_playful():
    hospital = Moment(id=12, person_id=1, type=rules.SENSITIVE, event_date=date(2026, 12, 29))
    today = date(2026, 12, 30)
    choice = rules.choose_nudge(today, [papa()], [hospital], [], allow_sensitive=True)
    assert choice.moment_id == 12
    assert choice.tone == "gentle"
    assert choice.tone != "playful"


# ---------- planned calls for the calendar ----------

def checkup(**kw) -> Moment:
    base = dict(id=10, person_id=2, type=rules.FOLLOW_UP, event_date=date(2026, 12, 29))
    base.update(kw)
    return Moment(**base)


def test_planned_calls_without_follow_ups_is_the_next_nudge_day():
    calls = rules.planned_calls(nani(), [], date(2026, 12, 28))
    assert calls == [rules.PlannedCall(date(2027, 1, 3), False, ())]


def test_planned_call_moves_up_for_a_checkup_and_says_what_to_ask():
    calls = rules.planned_calls(nani(), [checkup()], date(2026, 12, 28))
    assert calls == [rules.PlannedCall(date(2026, 12, 30), False, (10,))]


def test_planned_calls_adds_a_call_after_a_later_event():
    later = checkup(event_date=date(2027, 1, 10))
    calls = rules.planned_calls(nani(), [later], date(2026, 12, 28))
    assert [(c.date, c.moment_ids) for c in calls] == [
        (date(2027, 1, 3), ()),
        (date(2027, 1, 11), (10,)),
    ]


def test_overdue_call_is_planned_for_today_with_its_follow_up():
    calls = rules.planned_calls(nani(), [checkup()], date(2027, 1, 5))
    assert calls == [rules.PlannedCall(date(2027, 1, 5), True, (10,))]


def test_planned_calls_leave_out_sensitive_moments_by_default():
    hard = checkup(type=rules.SENSITIVE)
    calls = rules.planned_calls(nani(), [hard], date(2026, 12, 28))
    assert calls == [rules.PlannedCall(date(2027, 1, 3), False, ())]
