"""The call card, "Not today", and "Did you talk?" after a call.

The rules pick what goes on the card. Each moment shows its "Ask Papa..." line,
written and checked when it was saved, with the words the user approved below it.
"""

from __future__ import annotations

import base64
import sqlite3
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from . import rules, sarvam
from .db import get_db
from .rows import _d, _moment_out, _owned_person, _person_ref, _to_rule_moment, _to_rule_person, _user_rows
from .sessions import current_user_id
from .voice_api import _voice_language

router = APIRouter(prefix="/api/people/{person_id}")


class DayIn(BaseModel):
    date: date  # the visitor's own date, which can differ from the server's


class CalledIn(DayIn):
    moment_ids: list[int] = Field(default=[], max_length=10)  # what was on screen for the call


def _card(conn: sqlite3.Connection, user_id: int, person_id: int, today: date) -> dict:
    row = _owned_person(conn, user_id, person_id)
    _people, moments, _nudges, allow = _user_rows(conn, user_id)
    pick = rules.call_card(_to_rule_person(row), [_to_rule_moment(m) for m in moments], today, allow)
    by_id = {m["id"]: _moment_out(m) for m in moments}
    return {
        "person": _person_ref(row),
        "follow_up": by_id.get(pick.follow_up_id),
        "happy_memory": by_id.get(pick.happy_id),
        "question": pick.question,
    }


@router.get("/card")
def get_card(
    person_id: int,
    today: Optional[date] = Query(default=None),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Read-only: opening the card does not use up its moments."""
    return _card(conn, user_id, person_id, today or date.today())


def _line(moment: dict, today: date) -> str:
    """What to ask. Before an event it is too early to ask how it went, so the moment itself is used."""
    early = moment["type"] == rules.FOLLOW_UP and moment["event_date"] and moment["event_date"] >= today.isoformat()
    return moment["text"] if early or not moment["ask"] else moment["ask"]


@router.post("/card/speech")
def speak_card(
    person_id: int,
    body: DayIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Read the card aloud with Bulbul: the main words on screen. Nothing is saved."""
    card = _card(conn, user_id, person_id, body.date)
    parts = [_line(m, body.date) for m in (card["follow_up"], card["happy_memory"]) if m]
    text = "\n".join([*parts, card["question"]])
    try:
        audio = sarvam.speak(text, _voice_language(text))
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"audio": base64.b64encode(audio).decode("ascii")}


def _answer_nudge(conn: sqlite3.Connection, person_id: int, day: date, result: str) -> None:
    conn.execute(
        "UPDATE nudges SET result = ? WHERE person_id = ? AND send_date = ? AND result IS NULL",
        (result, person_id, day.isoformat()),
    )


def _snooze(conn: sqlite3.Connection, row: sqlite3.Row, day: date) -> date:
    """Leave the person alone until the next allowed day. Never shortens a longer wait."""
    until = rules.snooze_until(day, _to_rule_person(row).allowed_days)
    until = max(until, _d(row["snoozed_until"]) or until)
    conn.execute("UPDATE people SET snoozed_until = ? WHERE id = ?", (until.isoformat(), row["id"]))
    return until


@router.post("/not-today")
def not_today(
    person_id: int,
    body: DayIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    row = _owned_person(conn, user_id, person_id)
    until = _snooze(conn, row, body.date)
    _answer_nudge(conn, person_id, body.date, rules.NOT_TODAY)
    return {"snoozed_until": until.isoformat()}


@router.post("/called")
def called(
    person_id: int,
    body: CalledIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """ "Did you talk?" answered yes. Safe to send twice."""
    row = _owned_person(conn, user_id, person_id)
    day = body.date.isoformat()
    last = max(day, row["last_call_date"] or day)
    conn.execute("UPDATE people SET last_call_date = ? WHERE id = ?", (last, person_id))
    if not conn.execute(
        "SELECT 1 FROM calls WHERE person_id = ? AND date = ?", (person_id, day)
    ).fetchone():
        conn.execute("INSERT INTO calls (person_id, date) VALUES (?, ?)", (person_id, day))

    for moment_id in set(body.moment_ids):
        m = conn.execute(
            "SELECT * FROM moments WHERE id = ? AND person_id = ? AND approved = 1", (moment_id, person_id)
        ).fetchone()
        if m and rules.used_on_call(_to_rule_moment(m), body.date):
            conn.execute("UPDATE moments SET last_used = ? WHERE id = ?", (day, moment_id))

    # A due follow-up that was not on screen comes back on the next allowed day, not today.
    _snooze(conn, row, body.date)
    _answer_nudge(conn, person_id, body.date, rules.CALLED)
    return {"last_call_date": last}
