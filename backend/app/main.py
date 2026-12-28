"""Yaad Hai? API. Every route is scoped to the visitor's private session."""

from __future__ import annotations

import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Literal, Optional

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from . import rules
from .asks import write_asks
from .awake import keep_awake
from .calls_api import router as calls_router
from .chat_api import router as chat_router
from .db import get_db, init_db
from .delete_api import router as delete_router
from .documents_api import router as documents_router
from .notes_api import router as notes_router
from .records import add_record, records_by_id
from .rows import _days, _moment_out, _owned_person, _person_ref, _to_rule_moment, _to_rule_person, _user_rows
from .sample_api import router as sample_router
from .sessions import current_user_id
from .voice_api import router as voice_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    keep_awake()
    yield


app = FastAPI(title="Yaad Hai?", lifespan=lifespan)
app.include_router(notes_router)
app.include_router(documents_router)
app.include_router(voice_router)
app.include_router(chat_router)
app.include_router(calls_router)
app.include_router(sample_router)
app.include_router(delete_router)


# ---------- models ----------

class PersonIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    relation: str = Field(default="", max_length=40)
    phone: str = Field(pattern=r"^\+?[0-9][0-9 \-]{5,19}$")
    call_gap_days: int = Field(ge=1, le=90)
    allowed_days: list[int] = Field(min_length=1, max_length=7)
    preferred_time: Optional[str] = Field(default=None, pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    last_call_date: Optional[date] = None

    @field_validator("name", "relation", "phone")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()

    @field_validator("allowed_days")
    @classmethod
    def valid_days(cls, v: list[int]) -> list[int]:
        if any(d < 0 or d > 6 for d in v):
            raise ValueError("Days must be 0 (Monday) to 6 (Sunday).")
        return sorted(set(v))


class MomentIn(BaseModel):
    text: str = Field(min_length=1, max_length=500)
    type: Literal["follow_up", "funny", "sweet", "sensitive"]
    event_date: Optional[date] = None

    @field_validator("text")
    @classmethod
    def strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Write the moment first.")
        return v


# ---------- helpers ----------

def _person_out(row: sqlite3.Row, moments: list[rules.Moment], today: date, allow: bool) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "relation": row["relation"],
        "phone": row["phone"],
        "sample": bool(row["sample"]),
        "call_gap_days": row["call_gap_days"],
        "allowed_days": _days(row["allowed_days"]),
        "preferred_time": row["preferred_time"],
        "last_call_date": row["last_call_date"],
        "next_nudge_date": rules.person_due_date(
            _to_rule_person(row), moments, today, allow
        ).isoformat(),
    }


def _today(value: Optional[date]) -> date:
    return value or date.today()


# ---------- routes ----------

@app.get("/api/health")
def health():
    return {"ok": True}


@app.get("/api/people")
def list_people(
    today: Optional[date] = Query(default=None),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    day = _today(today)
    people, moments, _nudges, allow = _user_rows(conn, user_id)
    rule_moments = [_to_rule_moment(m) for m in moments]
    out = []
    for p in people:
        mine = [m for m in moments if m["person_id"] == p["id"]]
        item = _person_out(p, rule_moments, day, allow)
        item["moment_count"] = len(mine)
        # Home can be seen by anyone nearby, so a sensitive moment never appears there.
        shown = [m for m in mine if m["type"] != rules.SENSITIVE]
        item["latest_moment"] = _moment_out(shown[-1]) if shown else None
        out.append(item)
    return out


@app.post("/api/people", status_code=201)
def add_person(
    body: PersonIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    cur = conn.execute(
        """INSERT INTO people (user_id, name, relation, phone, call_gap_days,
                               allowed_days, preferred_time, last_call_date)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        (
            user_id,
            body.name,
            body.relation,
            body.phone,
            body.call_gap_days,
            ",".join(str(d) for d in body.allowed_days),
            body.preferred_time,
            body.last_call_date.isoformat() if body.last_call_date else None,
        ),
    )
    row = _owned_person(conn, user_id, cur.lastrowid)
    return _person_out(row, [], date.today(), False)


@app.get("/api/people/{person_id}")
def get_person(
    person_id: int,
    today: Optional[date] = Query(default=None),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    row = _owned_person(conn, user_id, person_id)
    moments = conn.execute(
        "SELECT * FROM moments WHERE person_id = ? AND approved = 1 ORDER BY id DESC",
        (person_id,),
    ).fetchall()
    allow = bool(
        conn.execute("SELECT allow_sensitive FROM users WHERE id = ?", (user_id,)).fetchone()[0]
    )
    out = _person_out(row, [_to_rule_moment(m) for m in moments], _today(today), allow)
    out["moments"] = [_moment_out(m) for m in moments]
    return out


@app.post("/api/people/{person_id}/moments", status_code=201)
def add_moment(
    person_id: int,
    body: MomentIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    person = _owned_person(conn, user_id, person_id)
    [ask] = write_asks([(person["name"], body.text, body.type)])  # before any write: this can take seconds
    # A typed moment is saved only when the user taps Save, which is their approval.
    cur = conn.execute(
        "INSERT INTO moments (person_id, text, type, event_date, approved, record_id, ask) VALUES (?, ?, ?, ?, 1, ?, ?)",
        (
            person_id,
            body.text,
            body.type,
            body.event_date.isoformat() if body.event_date else None,
            add_record(conn, user_id, "typed"),
            ask,
        ),
    )
    row = conn.execute("SELECT * FROM moments WHERE id = ?", (cur.lastrowid,)).fetchone()
    return _moment_out(row)


@app.get("/api/moments")
def list_moments(
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Every saved moment across the visitor's people, newest first, with the record it came from."""
    people, moments, _nudges, _allow = _user_rows(conn, user_id)
    by_id = {p["id"]: p for p in people}
    records = records_by_id(conn, user_id)
    return [
        {
            **_moment_out(m),
            "person": _person_ref(by_id[m["person_id"]]),
            "record": records.get(m["record_id"]),
        }
        for m in reversed(moments)
    ]


@app.get("/api/calendar")
def calendar(
    today: Optional[date] = Query(default=None),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Dated moments, and the days to call that follow from the nudge rules."""
    day = _today(today)
    people, moments, _nudges, allow = _user_rows(conn, user_id)
    by_id = {p["id"]: p for p in people}
    moment_by_id = {m["id"]: m for m in moments}
    items = [
        {
            "kind": "event",
            "date": m["event_date"],
            "person": _person_ref(by_id[m["person_id"]]),
            "moment": _moment_out(m),
        }
        for m in moments
        if m["event_date"]
    ]
    rule_moments = [_to_rule_moment(m) for m in moments]
    for p in people:
        mine = [m for m in moments if m["person_id"] == p["id"] and m["type"] != rules.SENSITIVE]
        for call in rules.planned_calls(_to_rule_person(p), rule_moments, day, allow):
            # The newest moment to bring up, leaving out events still to come by that day.
            past = [m for m in mine if not m["event_date"] or m["event_date"] < call.date.isoformat()]
            items.append(
                {
                    "kind": "call",
                    "date": call.date.isoformat(),
                    "person": _person_ref(p),
                    "time": p["preferred_time"],
                    "overdue": call.overdue,
                    "ask_about": [_moment_out(moment_by_id[i]) for i in call.moment_ids],
                    "last_moment": _moment_out(past[-1]) if past else None,
                    "question": rules.simple_question(call.date),
                }
            )
    items.sort(key=lambda i: (i["date"], i["kind"] == "call", i["person"]["id"]))
    return items


@app.get("/api/nudge/preview")
def preview_nudge(
    date_: Optional[date] = Query(default=None, alias="date"),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Run the nudge rules for any day. Read-only: nothing is sent or saved."""
    day = _today(date_)
    people, moments, nudges, allow = _user_rows(conn, user_id)
    choice = rules.choose_nudge(
        day,
        [_to_rule_person(p) for p in people],
        [_to_rule_moment(m) for m in moments],
        [
            rules.SentNudge(n["person_id"], date.fromisoformat(n["send_date"]), n["result"])
            for n in nudges
        ],
        allow_sensitive=allow,
    )
    if choice is None:
        return {"date": day.isoformat(), "nudge": None}
    person = next(p for p in people if p["id"] == choice.person_id)
    moment = next((m for m in moments if m["id"] == choice.moment_id), None)
    return {
        "date": day.isoformat(),
        "nudge": {
            "person": _person_ref(person),
            "moment": _moment_out(moment) if moment else None,
            "kind": choice.kind,
            "tone": choice.tone,
            "question": choice.question,
            "offer_longer_gap": choice.offer_longer_gap,
        },
    }


# ---------- built frontend ----------

# In production one service serves both. Keep this last so it never hides an /api route.
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if FRONTEND_DIST.is_dir():
    app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
