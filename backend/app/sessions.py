"""Private visitor sessions.

Each visitor gets a random token in an httpOnly cookie. Only a hash of the
token is stored, and every query is filtered by the visitor's user id.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3

from fastapi import Depends, Request, Response

from .db import get_db

COOKIE_NAME = "yh_session"
COOKIE_MAX_AGE = 60 * 60 * 24 * 180  # 180 days


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _remember(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        max_age=COOKIE_MAX_AGE,
        httponly=True,
        samesite="lax",
        secure=os.environ.get("COOKIE_SECURE", "false").lower() == "true",
    )


def current_user_id(
    request: Request, response: Response, conn: sqlite3.Connection = Depends(get_db, scope="function")
) -> int:
    token = request.cookies.get(COOKIE_NAME)
    if token:
        row = conn.execute(
            "SELECT id FROM users WHERE session_token_hash = ?", (_hash(token),)
        ).fetchone()
        if row:
            _remember(response, token)  # the 180 days start again with every visit
            return row["id"]

    token = secrets.token_urlsafe(32)
    cur = conn.execute("INSERT INTO users (session_token_hash) VALUES (?)", (_hash(token),))
    conn.commit()  # do not hold a write open while a slow Sarvam call runs
    _remember(response, token)
    return cur.lastrowid
