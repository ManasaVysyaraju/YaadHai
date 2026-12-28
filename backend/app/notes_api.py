"""Voice notes, call uploads and approving cards.

Audio is written to a private temp folder, sent to Sarvam and deleted right after
transcription, even if a later step fails. Transcripts are never saved. Cards and
the summary are saved only when the user approves them.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
import threading
import time
import uuid
from datetime import date, datetime
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field, field_validator

from . import notes, sarvam
from .asks import write_asks
from .db import get_db
from .records import SUMMARY_MAX, Kind, add_record, now_utc, summarize
from .sessions import current_user_id

router = APIRouter(prefix="/api")

NOTE_MAX_BYTES = 5 * 1024 * 1024  # 30 seconds of audio is far smaller
CALL_MAX_BYTES = 200 * 1024 * 1024
CALL_EXTENSIONS = {".mp3", ".m4a", ".mp4", ".wav", ".aac", ".ogg", ".opus", ".flac", ".amr", ".webm", ".wma", ".aiff"}
NOTE_TYPES = {
    "audio/webm": ".webm",
    "audio/ogg": ".ogg",
    "audio/mp4": ".m4a",
    "audio/mpeg": ".mp3",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
    "audio/aac": ".aac",
}
JOB_KEEP_SECONDS = 60 * 60


# ---------- helpers ----------

def _people(conn: sqlite3.Connection, user_id: int) -> list[dict]:
    rows = conn.execute(
        "SELECT id, name, relation FROM people WHERE user_id = ? ORDER BY id", (user_id,)
    ).fetchall()
    return [dict(r) for r in rows]


def _check_person(people: list[dict], person_id: Optional[int]) -> None:
    if person_id is not None and person_id not in {p["id"] for p in people}:
        raise HTTPException(status_code=404, detail="Person not found.")


def _save_upload(upload: UploadFile, folder: str, name: str, limit: int, what: str = "recording") -> str:
    """Stream the upload to disk, refusing files over the size limit."""
    path = os.path.join(folder, name)
    size = 0
    with open(path, "wb") as out:
        while chunk := upload.file.read(1024 * 1024):
            size += len(chunk)
            if size > limit:
                raise HTTPException(status_code=413, detail=f"That {what} is too large. The limit is {limit // (1024 * 1024)} MB.")
            out.write(chunk)
    if size == 0:
        raise HTTPException(status_code=400, detail=f"The {what} was empty. Please try again.")
    return path


def _keyterms(people: list[dict]) -> list[str]:
    terms = []
    for p in people:
        for t in (p["name"], p.get("relation")):
            if t and t not in terms:
                terms.append(t)
    return terms


# ---------- voice note (up to 30 seconds) ----------

@router.post("/notes/voice")
def voice_note(
    audio: UploadFile = File(...),
    person_id: Optional[int] = Form(default=None),
    today: Optional[date] = Form(default=None),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    people = _people(conn, user_id)
    _check_person(people, person_id)
    content_type = (audio.content_type or "").split(";")[0].strip().lower()
    ext = NOTE_TYPES.get(content_type)
    if ext is None:
        raise HTTPException(status_code=415, detail="This browser recorded audio in a format the app cannot read.")

    recorded_at = now_utc().isoformat()
    folder = tempfile.mkdtemp(prefix="yh-note-")
    try:
        path = _save_upload(audio, folder, "note" + ext, NOTE_MAX_BYTES)
        try:
            transcript = sarvam.transcribe_note(path, content_type, _keyterms(people))
        finally:
            shutil.rmtree(folder, ignore_errors=True)  # delete audio right after transcription
        if not transcript:
            raise sarvam.SarvamError("We could not hear anything in that note. Please try again.")
        cards = notes.find_moments(transcript, today or date.today(), people, person_id)
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=502, detail=str(e))
    finally:
        shutil.rmtree(folder, ignore_errors=True)
    return {"transcript": transcript, "cards": cards, "recorded_at": recorded_at}


# ---------- call recording upload (Batch API, runs in the background) ----------

_jobs: dict[str, dict] = {}
_jobs_lock = threading.Lock()


def _clean_old_jobs() -> None:
    cutoff = time.time() - JOB_KEEP_SECONDS
    with _jobs_lock:
        for job_id in [j for j, v in _jobs.items() if v["created"] < cutoff]:
            del _jobs[job_id]


def _run_call_job(job_id: str, folder: str, path: str, people: list[dict], person_id, today: date) -> None:
    try:
        try:
            _set_job(job_id, stage="transcribing")
            transcript = sarvam.transcribe_call(path, _keyterms(people))
        finally:
            shutil.rmtree(folder, ignore_errors=True)  # delete audio right after transcription
        if not transcript:
            raise sarvam.SarvamError("We could not hear anything in that recording.")
        _set_job(job_id, stage="finding_moments")
        cards = notes.find_moments(transcript, today, people, person_id)
        _set_job(job_id, state="done", stage="done", cards=cards)
    except sarvam.SarvamError as e:
        _set_job(job_id, state="failed", error=str(e))
    except Exception:  # noqa: BLE001
        _set_job(job_id, state="failed", error="Something went wrong while reading the recording. Please try again.")
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _set_job(job_id: str, **fields) -> None:
    with _jobs_lock:
        if job_id in _jobs:
            _jobs[job_id].update(fields)


# Tests replace this to run jobs inline.
def _start_thread(target, *args) -> None:
    threading.Thread(target=target, args=args, daemon=True).start()


@router.post("/notes/call", status_code=202)
def upload_call(
    audio: UploadFile = File(...),
    consent: bool = Form(default=False),
    person_id: Optional[int] = Form(default=None),
    today: Optional[date] = Form(default=None),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    if not consent:
        raise HTTPException(
            status_code=400,
            detail="Please confirm that everyone on the call agreed to the recording.",
        )
    people = _people(conn, user_id)
    _check_person(people, person_id)
    ext = os.path.splitext(audio.filename or "")[1].lower()
    if ext not in CALL_EXTENSIONS:
        raise HTTPException(
            status_code=415,
            detail="Please upload an audio file such as MP3, M4A, WAV, AAC, OGG or AMR.",
        )

    folder = tempfile.mkdtemp(prefix="yh-call-")
    try:
        path = _save_upload(audio, folder, "call" + ext, CALL_MAX_BYTES)
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise

    return {"job_id": start_call_job(user_id, folder, path, people, person_id, today or date.today())}


def start_call_job(
    user_id: int, folder: str, path: str, people: list[dict], person_id: Optional[int], today: date
) -> str:
    """Read a call in the background. The job deletes `folder` when it is done with the audio."""
    return start_job(user_id, _run_call_job, folder, path, people, person_id, today)


def start_job(user_id: int, run, *args) -> str:
    """Run `run(job_id, *args)` in the background. The browser asks for its progress below."""
    _clean_old_jobs()
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {
            "user_id": user_id,
            "state": "working",
            "stage": "uploading",
            "cards": None,
            "error": None,
            "recorded_at": now_utc().isoformat(),
            "created": time.time(),
        }
    _start_thread(run, job_id, *args)
    return job_id


@router.get("/notes/call/{job_id}")
def call_status(job_id: str, user_id: int = Depends(current_user_id)):
    with _jobs_lock:
        job = _jobs.get(job_id)
        if job is None or job["user_id"] != user_id:
            raise HTTPException(status_code=404, detail="That upload was not found. Please upload it again.")
        out = {k: job[k] for k in ("state", "stage", "cards", "error", "recorded_at")}
        if job["state"] in ("done", "failed"):
            del _jobs[job_id]  # cards are handed over once and not kept
    return out


# ---------- approve cards ----------

class CardIn(BaseModel):
    person_id: int
    text: str = Field(min_length=1, max_length=500)
    type: Literal["follow_up", "funny", "sweet", "sensitive"]
    event_date: Optional[date] = None

    @field_validator("text")
    @classmethod
    def strip(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("A card is empty.")
        return v


class KeptCardsIn(BaseModel):
    cards: list[CardIn] = Field(min_length=1, max_length=20)


class CardsIn(KeptCardsIn):
    source: Kind = "chat"
    recorded_at: Optional[datetime] = None
    summary: Optional[str] = Field(default=None, max_length=SUMMARY_MAX)


def _names(conn: sqlite3.Connection, user_id: int, cards: list[CardIn]) -> dict[int, str]:
    names = {p["id"]: p["name"] for p in _people(conn, user_id)}
    if any(c.person_id not in names for c in cards):
        raise HTTPException(status_code=404, detail="Person not found.")
    return names


@router.post("/notes/summary")
def summary(
    body: KeptCardsIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """A short summary of the cards the user is keeping, for them to check. Saves nothing."""
    names = _names(conn, user_id, body.cards)
    try:
        return {"summary": summarize([(names[c.person_id], c.text) for c in body.cards])}
    except sarvam.SarvamError as e:
        raise HTTPException(status_code=502, detail=str(e))


@router.post("/moments/approve", status_code=201)
def approve_cards(
    body: CardsIn,
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    """Save only the cards the user kept, as one record with its time and approved summary."""
    names = _names(conn, user_id, body.cards)
    # Before any write: this can take a few seconds.
    asks = write_asks([(names[c.person_id], c.text, c.type) for c in body.cards])
    record_id = add_record(conn, user_id, body.source, body.recorded_at, body.summary)
    saved = []
    for c, ask in zip(body.cards, asks):
        cur = conn.execute(
            "INSERT INTO moments (person_id, text, type, event_date, approved, record_id, ask) VALUES (?, ?, ?, ?, 1, ?, ?)",
            (c.person_id, c.text, c.type, c.event_date.isoformat() if c.event_date else None, record_id, ask),
        )
        saved.append(cur.lastrowid)
    return {"saved": len(saved)}
