"""Let visitors delete one moment, one person, or everything they saved."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Response

from .db import get_db
from .rows import _owned_person
from .sessions import COOKIE_NAME, current_user_id

router = APIRouter(prefix="/api")


def _forget_records(conn: sqlite3.Connection, user_id: int, record_ids: list[int]) -> None:
    """A summary may mention what was deleted, so it goes too. Empty records are removed."""
    for record_id in record_ids:
        conn.execute("UPDATE records SET summary = NULL WHERE id = ? AND user_id = ?", (record_id, user_id))
        conn.execute(
            """DELETE FROM records WHERE id = ? AND user_id = ?
               AND NOT EXISTS (SELECT 1 FROM moments WHERE record_id = records.id)""",
            (record_id, user_id),
        )


@router.delete("/moments/{moment_id}", status_code=204)
def delete_moment(
    moment_id: int,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    row = conn.execute(
        "SELECT m.record_id FROM moments m JOIN people p ON p.id = m.person_id WHERE m.id = ? AND p.user_id = ?",
        (moment_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Moment not found.")
    conn.execute("DELETE FROM moments WHERE id = ?", (moment_id,))
    if row["record_id"]:
        _forget_records(conn, user_id, [row["record_id"]])


@router.delete("/people/{person_id}", status_code=204)
def delete_person(
    person_id: int,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Removes the person with their moments, nudges and calls."""
    _owned_person(conn, user_id, person_id)
    records = conn.execute(
        "SELECT DISTINCT record_id FROM moments WHERE person_id = ? AND record_id IS NOT NULL", (person_id,)
    ).fetchall()
    conn.execute("DELETE FROM people WHERE id = ? AND user_id = ?", (person_id, user_id))
    _forget_records(conn, user_id, [r["record_id"] for r in records])


@router.delete("/everything", status_code=204)
def delete_everything(
    response: Response,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Removes the visitor and all they saved. Their next visit starts fresh."""
    conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
    response.delete_cookie(COOKIE_NAME)
