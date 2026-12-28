"""Hear a saved card (Bulbul) or see it in another language (Mayura).

Works only on the visitor's own approved moments. Translations and audio are
returned to the browser and never saved.
"""

from __future__ import annotations

import base64
import sqlite3
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from . import sarvam
from .db import get_db
from .sessions import current_user_id

router = APIRouter(prefix="/api/moments")

# Languages supported by both Mayura v1 and Bulbul v4 Flash.
Language = Literal[
    "bn-IN", "gu-IN", "hi-IN", "kn-IN", "ml-IN", "mr-IN", "od-IN", "pa-IN", "ta-IN", "te-IN"
]


class TranslateIn(BaseModel):
    language: Language


class SpeechIn(BaseModel):
    # "original" reads the card exactly as it was saved.
    language: Language | Literal["original"] = "original"


# Unicode blocks of the scripts Bulbul can read. Devanagari is read as Hindi.
SCRIPTS = [
    ("\u0900", "\u097f", "hi-IN"),
    ("\u0980", "\u09ff", "bn-IN"),
    ("\u0a00", "\u0a7f", "pa-IN"),
    ("\u0a80", "\u0aff", "gu-IN"),
    ("\u0b00", "\u0b7f", "od-IN"),
    ("\u0b80", "\u0bff", "ta-IN"),
    ("\u0c00", "\u0c7f", "te-IN"),
    ("\u0c80", "\u0cff", "kn-IN"),
    ("\u0d00", "\u0d7f", "ml-IN"),
]


def _voice_language(text: str) -> str:
    """Pick the voice from the script, as cards keep the words as they were said."""
    for ch in text:
        for first, last, language in SCRIPTS:
            if first <= ch <= last:
                return language
    return "en-IN"


def _moment(conn: sqlite3.Connection, user_id: int, moment_id: int) -> tuple[str, str]:
    """The words on the card, and the name of the person it is about."""
    row = conn.execute(
        """SELECT m.text, p.name FROM moments m JOIN people p ON p.id = m.person_id
           WHERE m.id = ? AND p.user_id = ? AND m.approved = 1""",
        (moment_id, user_id),
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Moment not found.")
    return row["text"], row["name"]


@router.post("/{moment_id}/translate")
def translate_moment(
    moment_id: int,
    body: TranslateIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    text, name = _moment(conn, user_id, moment_id)
    try:
        return {"text": sarvam.translate(text, body.language, [name])}
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/{moment_id}/speech")
def speak_moment(
    moment_id: int,
    body: SpeechIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Returns the spoken text with the audio, so the screen always matches the voice."""
    text, name = _moment(conn, user_id, moment_id)
    voice_language = _voice_language(text)
    try:
        if body.language != "original":
            text = sarvam.translate(text, body.language, [name])
            voice_language = body.language
        audio = sarvam.speak(text, voice_language)
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {"text": text, "audio": base64.b64encode(audio).decode("ascii")}
