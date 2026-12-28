"""Upload a photo or document and get draft cards.

The file is deleted as soon as Sarvam has read it, even if a later step fails, and
the text is never saved. Progress is read from /api/notes/call/{job_id}.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile

from . import documents, sarvam
from .db import get_db
from .notes_api import _check_person, _people, _save_upload, _set_job, start_job
from .sessions import current_user_id

router = APIRouter(prefix="/api")

MAX_BYTES = 20 * 1024 * 1024
TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _run_document_job(
    job_id: str, folder: str, path: str, instruction: str, people: list[dict], person_id: Optional[int], today: date
) -> None:
    try:
        try:
            _set_job(job_id, stage="reading")
            text = sarvam.read_document(path, TYPES[os.path.splitext(path)[1]])
        finally:
            shutil.rmtree(folder, ignore_errors=True)  # delete the file right after it is read
        if not text:
            raise sarvam.SarvamError("We could not find any words in that. Try a clearer photo, taken straight on.")
        _set_job(job_id, stage="finding_details")
        cards = documents.find_cards(text, instruction, today, people, person_id)
        _set_job(job_id, state="done", stage="done", cards=cards)
    except sarvam.SarvamError as e:
        _set_job(job_id, state="failed", error=str(e))
    except Exception:  # noqa: BLE001
        _set_job(job_id, state="failed", error="Something went wrong while reading the document. Please try again.")


@router.post("/notes/document", status_code=202)
def upload_document(
    file: UploadFile = File(...),
    instruction: str = Form(default="", max_length=300),
    person_id: Optional[int] = Form(default=None),
    today: Optional[date] = Form(default=None),
    user_id: int = Depends(current_user_id),
    conn: sqlite3.Connection = Depends(get_db, scope="function"),
):
    people = _people(conn, user_id)
    _check_person(people, person_id)
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ext not in TYPES:
        raise HTTPException(status_code=415, detail="Please upload a JPG or PNG photo, a PDF or a Word (.docx) file.")
    folder = tempfile.mkdtemp(prefix="yh-doc-")
    try:
        # A plain name: the visitor's own file name can hold private details.
        path = _save_upload(file, folder, "document" + ext, MAX_BYTES, what="file")
    except Exception:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    job_id = start_job(
        user_id, _run_document_job, folder, path, instruction.strip(), people, person_id, today or date.today()
    )
    return {"job_id": job_id}
