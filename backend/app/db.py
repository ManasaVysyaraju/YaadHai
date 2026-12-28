"""Storage: a local SQLite file, or a Turso database when its keys are set.

Tables follow PLAN.md, "Data to store".
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Iterator

from dotenv import load_dotenv

from . import turso

BACKEND_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BACKEND_DIR.parent / ".env")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id                 INTEGER PRIMARY KEY,
    session_token_hash TEXT NOT NULL UNIQUE,
    name               TEXT,
    language           TEXT NOT NULL DEFAULT 'en-IN',
    telegram_chat_id   TEXT,
    quiet_start        TEXT NOT NULL DEFAULT '22:00',
    quiet_end          TEXT NOT NULL DEFAULT '08:00',
    allow_sensitive    INTEGER NOT NULL DEFAULT 0,
    created_at         TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS people (
    id             INTEGER PRIMARY KEY,
    user_id        INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name           TEXT NOT NULL,
    relation       TEXT NOT NULL DEFAULT '',
    phone          TEXT NOT NULL,
    call_gap_days  INTEGER NOT NULL,
    allowed_days   TEXT NOT NULL,          -- weekdays, e.g. "0,1,2,4,5" (0 = Monday)
    preferred_time TEXT,                   -- "HH:MM"
    last_call_date TEXT,                   -- ISO date
    snoozed_until  TEXT,                   -- ISO date, set by "Not today"
    sample         INTEGER NOT NULL DEFAULT 0  -- 1 for the invented sample family
);

CREATE TABLE IF NOT EXISTS records (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL CHECK (kind IN ('voice_note', 'call', 'chat', 'typed')),
    created_at TEXT NOT NULL,              -- UTC, ISO
    summary    TEXT,                       -- approved by the user, from the cards they kept
    from_document INTEGER NOT NULL DEFAULT 0  -- 1 for an uploaded photo or document (kind is then "typed")
);

CREATE TABLE IF NOT EXISTS moments (
    id         INTEGER PRIMARY KEY,
    person_id  INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    text       TEXT NOT NULL,
    type       TEXT NOT NULL CHECK (type IN ('follow_up', 'funny', 'sweet', 'sensitive')),
    event_date TEXT,
    approved   INTEGER NOT NULL DEFAULT 0,
    last_used  TEXT,
    record_id  INTEGER REFERENCES records(id) ON DELETE SET NULL,  -- empty for moments saved before Dec 27
    ask        TEXT                        -- "Ask Papa...", or empty to show the text
);

CREATE TABLE IF NOT EXISTS nudges (
    id        INTEGER PRIMARY KEY,
    person_id INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    moment_id INTEGER REFERENCES moments(id) ON DELETE SET NULL,
    send_date TEXT NOT NULL,
    send_time TEXT,
    text      TEXT NOT NULL DEFAULT '',
    result    TEXT CHECK (result IS NULL OR result IN ('called', 'not_today', 'ignored'))
);

CREATE TABLE IF NOT EXISTS calls (
    id         INTEGER PRIMARY KEY,
    person_id  INTEGER NOT NULL REFERENCES people(id) ON DELETE CASCADE,
    date       TEXT NOT NULL,
    note_added INTEGER NOT NULL DEFAULT 0
);
"""


def database_path() -> str:
    return os.environ.get("DATABASE_PATH") or str(BACKEND_DIR / "yaadhai.db")


def connect() -> sqlite3.Connection | turso.Connection:
    url = os.environ.get("DATABASE_URL", "").strip()
    if url:
        token = os.environ.get("AUTH_TOKEN", "").strip()
        if not token:
            raise RuntimeError("DATABASE_URL is set, but AUTH_TOKEN is missing.")
        return turso.connect(url, token)  # foreign keys are always on there
    # FastAPI may open, use and close one request's connection on different worker
    # threads. That is safe here: a connection is never shared between requests.
    conn = sqlite3.connect(database_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    with connect() as conn:
        conn.executescript(SCHEMA)
        # Databases made before records existed: add the column and keep every moment.
        moment_columns = {c["name"] for c in conn.execute("PRAGMA table_info(moments)")}
        if "ask" not in moment_columns:
            conn.execute("ALTER TABLE moments ADD COLUMN ask TEXT")
        if "record_id" not in moment_columns:
            conn.execute("ALTER TABLE moments ADD COLUMN record_id INTEGER REFERENCES records(id) ON DELETE SET NULL")
        if "from_document" not in {c["name"] for c in conn.execute("PRAGMA table_info(records)")}:
            conn.execute("ALTER TABLE records ADD COLUMN from_document INTEGER NOT NULL DEFAULT 0")
        if "sample" not in {c["name"] for c in conn.execute("PRAGMA table_info(people)")}:
            conn.execute("ALTER TABLE people ADD COLUMN sample INTEGER NOT NULL DEFAULT 0")


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request, committed on success.

    Always use it with scope="function", so the save is final before the visitor hears "saved".
    """
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
