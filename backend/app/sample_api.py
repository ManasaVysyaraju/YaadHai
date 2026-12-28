"""Try the app with an invented call and family.

The sample family is marked in the database, kept apart from the visitor's own
people when the call is read, and can be removed in one go.
"""

from __future__ import annotations

import shutil
import sqlite3
import tempfile
from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import sample_call, sarvam
from .db import get_db
from .notes_api import start_call_job
from .rows import _person_ref
from .sessions import current_user_id

router = APIRouter(prefix="/api/sample")

# name, relation, phone, call gap, days since the last call. Indian numbers never
# start with 0, so a tap on Call cannot reach a real person.
FAMILY = [
    ("Papa", "Father", "+91 00000 00001", 3, 4),
    ("Mummy", "Mother", "+91 00000 00002", 3, 1),
    ("Nani", "Grandmother", "+91 00000 00003", 7, 2),
]


class DayIn(BaseModel):
    date: date


def _family(conn: sqlite3.Connection, user_id: int) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM people WHERE user_id = ? AND sample = 1 ORDER BY id", (user_id,)
    ).fetchall()


@router.get("")
def sample(user_id: int = Depends(current_user_id), conn: sqlite3.Connection = Depends(get_db, scope="function")):
    """The words of the call, and the sample family if this visitor already has it."""
    return {
        "lines": [{"who": who, "text": text} for who, text in sample_call.LINES],
        "people": [_person_ref(p) for p in _family(conn, user_id)],
    }


@router.get("/call.wav")
def audio():
    try:
        return FileResponse(sample_call.audio_path(), media_type="audio/wav")
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/call", status_code=202)
def read_sample_call(
    body: DayIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Add the sample family once, then read the call exactly like an upload."""
    try:
        source = sample_call.audio_path()
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=502, detail=str(e))
    if not _family(conn, user_id):
        for name, relation, phone, gap, ago in FAMILY:
            conn.execute(
                """INSERT INTO people (user_id, name, relation, phone, call_gap_days,
                                       allowed_days, last_call_date, sample)
                   VALUES (?, ?, ?, ?, ?, '0,1,2,3,4,5,6', ?, 1)""",
                (user_id, name, relation, phone, gap, (body.date - timedelta(days=ago)).isoformat()),
            )
    family = _family(conn, user_id)
    papa = next(p for p in family if p["name"] == "Papa")

    folder = tempfile.mkdtemp(prefix="yh-call-")
    try:
        path = shutil.copy(source, folder)  # the job deletes its copy
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    people = [{"id": p["id"], "name": p["name"], "relation": p["relation"]} for p in family]
    job_id = start_call_job(user_id, folder, path, people, papa["id"], body.date)
    return {"job_id": job_id, "people": [_person_ref(p) for p in family]}


@router.delete("", status_code=204)
def remove_sample(user_id: int = Depends(current_user_id), conn: sqlite3.Connection = Depends(get_db, scope="function")):
    """Remove the sample family, its moments, and records that were only about it."""
    conn.execute(
        """DELETE FROM records WHERE user_id = ?1
           AND id IN (SELECT m.record_id FROM moments m JOIN people p ON p.id = m.person_id
                      WHERE p.user_id = ?1 AND p.sample = 1)
           AND id NOT IN (SELECT m.record_id FROM moments m JOIN people p ON p.id = m.person_id
                          WHERE p.user_id = ?1 AND p.sample = 0 AND m.record_id IS NOT NULL)""",
        (user_id,),
    )
    conn.execute("DELETE FROM people WHERE user_id = ? AND sample = 1", (user_id,))
