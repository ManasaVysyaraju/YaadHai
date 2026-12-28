"""Reading one visitor's rows, and turning them into rule inputs and API output."""

from __future__ import annotations

import sqlite3
from datetime import date
from typing import Optional

from fastapi import HTTPException

from . import rules


def _d(value: Optional[str]) -> Optional[date]:
    return date.fromisoformat(value) if value else None


def _days(value: str) -> list[int]:
    return [int(x) for x in value.split(",") if x != ""]


def _to_rule_person(row: sqlite3.Row) -> rules.Person:
    return rules.Person(
        id=row["id"],
        name=row["name"],
        call_gap_days=row["call_gap_days"],
        allowed_days=frozenset(_days(row["allowed_days"])),
        last_call=_d(row["last_call_date"]),
        snoozed_until=_d(row["snoozed_until"]),
    )


def _to_rule_moment(row: sqlite3.Row) -> rules.Moment:
    return rules.Moment(
        id=row["id"],
        person_id=row["person_id"],
        type=row["type"],
        event_date=_d(row["event_date"]),
        last_used=_d(row["last_used"]),
    )


def _owned_person(conn: sqlite3.Connection, user_id: int, person_id: int) -> sqlite3.Row:
    row = conn.execute(
        "SELECT * FROM people WHERE id = ? AND user_id = ?", (person_id, user_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Person not found.")
    return row


def _user_rows(conn: sqlite3.Connection, user_id: int):
    queries = [
        "SELECT * FROM people WHERE user_id = ? ORDER BY id",
        """SELECT m.* FROM moments m JOIN people p ON p.id = m.person_id
           WHERE p.user_id = ? AND m.approved = 1 ORDER BY m.id""",
        """SELECT n.* FROM nudges n JOIN people p ON p.id = n.person_id
           WHERE p.user_id = ? ORDER BY n.id""",
        "SELECT allow_sensitive FROM users WHERE id = ?",
    ]
    if hasattr(conn, "execute_all"):  # Turso: one trip over the internet instead of four
        results = conn.execute_all([(q, (user_id,)) for q in queries])
    else:
        results = [conn.execute(q, (user_id,)) for q in queries]
    people, moments, nudges, users = (r.fetchall() for r in results)
    return people, moments, nudges, bool(users[0]["allow_sensitive"])


def _moment_out(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "text": row["text"],
        "ask": row["ask"],
        "type": row["type"],
        "event_date": row["event_date"],
        "last_used": row["last_used"],
    }


def _person_ref(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "relation": row["relation"],
        "phone": row["phone"],
        "sample": bool(row["sample"]),
    }
