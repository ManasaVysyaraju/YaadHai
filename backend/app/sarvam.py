"""Sarvam API calls. Backend only; the key never reaches the browser.

Docs checked Dec 25, 2026:
  Speech to text (sync):  https://docs.sarvam.ai/api-reference/speech-to-text/transcribe
  Speech to text (batch): https://docs.sarvam.ai/api/api-guides-tutorials/speech-to-text/batch-api
  Chat completions:       https://docs.sarvam.ai/api-reference/chat/chat-completions-v1
  Text to speech:         https://docs.sarvam.ai/api-reference/text-to-speech/convert
  Translation:            https://docs.sarvam.ai/api-reference/text/translate-text

Docs checked Dec 26, 2026:
  Dictate (clip):         https://docs.sarvam.ai/api-reference/dictate/clip
  Decisions (Prism):      https://docs.sarvam.ai/api-reference/decisions/systemone

Docs checked Dec 28, 2026:
  Document AI (Parse):    https://docs.sarvam.ai/doc-ai/parse/configuration
"""

from __future__ import annotations

import base64
import binascii
import json
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Sequence

import httpx

BASE = "https://api.sarvam.ai"
STT_MODEL = "saaras:v4"
CHAT_MODEL = "sarvam-105b"
SPEECH_MODEL = "bulbul:v4-flash"
SPEECH_VOICE = "shubh_enhi_ads"
TRANSLATE_MODEL = "mayura:v1"
DECISION_MODEL = "sarvam-prism"
CALL_TIMEOUT_SECONDS = 15 * 60
DOCUMENT_TIMEOUT_SECONDS = 4 * 60
DOCUMENT_POLL_SECONDS = 1.5


class SarvamError(Exception):
    """An error with a message that is safe and clear to show the user."""


def _key() -> str:
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if not key:
        raise SarvamError("The app is missing its Sarvam key. Add SARVAM_API_KEY to .env.")
    return key


def _http_error(res: httpx.Response, what: str) -> SarvamError:
    try:
        detail = res.json().get("error", {}).get("message", "")
    except ValueError:
        detail = ""
    if res.status_code in (401, 403):
        return SarvamError("Sarvam refused the API key. Check SARVAM_API_KEY in .env.")
    if res.status_code == 402:
        return SarvamError("The Sarvam account is out of credits.")
    if res.status_code == 429:
        return SarvamError(f"Sarvam is busy right now. Wait a moment and try {what} again.")
    if res.status_code in (400, 422) and detail:
        return SarvamError(f"Sarvam could not handle {what}: {detail}")
    return SarvamError(f"Sarvam had a problem with {what} (error {res.status_code}). Please try again.")


def transcribe_note(path: str, content_type: str, keyterms: Sequence[str] = ()) -> str:
    """Short voice note (up to 30 seconds) with Saaras v4 in codemix mode."""
    data = {"model": STT_MODEL, "mode": "codemix", "language_code": "unknown"}
    if keyterms:
        data["keyterms"] = json.dumps(list(keyterms)[:20])
    try:
        with open(path, "rb") as f:
            res = httpx.post(
                f"{BASE}/speech-to-text",
                headers={"api-subscription-key": _key()},
                files={"file": (Path(path).name, f, content_type or "application/octet-stream")},
                data=data,
                timeout=60,
            )
    except httpx.HTTPError:
        raise SarvamError("Could not reach Sarvam to turn your note into text. Please try again.")
    if res.status_code != 200:
        raise _http_error(res, "your voice note")
    return (res.json().get("transcript") or "").strip()


def transcribe_call(path: str, keyterms: Sequence[str] = ()) -> str:
    """Long call recording with the Saaras v4 Batch API, two speakers.

    Returns the transcript as "Speaker 1: ..." lines. Result files are written to
    a temporary folder and deleted before returning.
    """
    from sarvamai import SarvamAI  # imported here so tests do not need the SDK

    out_dir = tempfile.mkdtemp(prefix="yh-call-")
    try:
        client = SarvamAI(api_subscription_key=_key())
        job = client.speech_to_text_job.create_job(
            model=STT_MODEL,
            mode="codemix",
            language_code="unknown",
            with_diarization=True,
            num_speakers=2,
            keyterms=list(keyterms)[:20] or None,
        )
        job.upload_files(file_paths=[path], timeout=300)
        job.start()
        status = job.wait_until_complete(poll_interval=5, timeout=CALL_TIMEOUT_SECONDS)
        if str(status.job_state).lower() != "completed":
            raise SarvamError("Sarvam could not turn the recording into text. Please try again.")
        results = job.get_file_results()
        if results.get("failed") and not results.get("successful"):
            reason = results["failed"][0].get("error_message") or "unknown reason"
            raise SarvamError(f"Sarvam could not read the recording: {reason}")
        job.download_outputs(output_dir=out_dir)
        lines = []
        for out in sorted(Path(out_dir).glob("*.json")):
            lines.append(_call_text(json.loads(out.read_text(encoding="utf-8"))))
        return "\n".join(line for line in lines if line).strip()
    except SarvamError:
        raise
    except TimeoutError:
        raise SarvamError("The recording took too long to process. Try a shorter recording.")
    except Exception as e:  # SDK and network errors
        status = getattr(e, "status_code", None)
        if status in (401, 403):
            raise SarvamError("Sarvam refused the API key. Check SARVAM_API_KEY in .env.")
        raise SarvamError("Something went wrong while Sarvam read the recording. Please try again.")
    finally:
        shutil.rmtree(out_dir, ignore_errors=True)


def read_document(path: str, content_type: str) -> str:
    """The words in a photo, PDF or Word file, with Sarvam Document AI. Tables come back as HTML."""
    what = "your document"
    jobs = f"{BASE}/doc-ai/v1/job"
    headers = {"api-subscription-key": _key()}
    # Several requests in a row: reconnect if one fails, so a blip does not lose the upload.
    client = httpx.Client(headers=headers, transport=httpx.HTTPTransport(retries=3), timeout=30)
    try:
        with open(path, "rb") as f:
            res = client.post(
                f"{jobs}/parse",
                files={"file": (Path(path).name, f, content_type)},
                data={"output_format": "md", "content_type": "mixed"},  # printed and handwritten
                timeout=120,
            )
        if res.status_code not in (200, 201, 202):
            raise _http_error(res, what)
        job = f"{jobs}/{res.json()['job_id']}"
        deadline = time.monotonic() + DOCUMENT_TIMEOUT_SECONDS
        while True:
            res = client.get(f"{job}/status")
            if res.status_code != 200:
                raise _http_error(res, what)
            status = res.json()["status"]
            if status not in ("pending", "running"):
                break
            if time.monotonic() > deadline:
                raise SarvamError("The document took too long to read. Try a shorter one.")
            time.sleep(DOCUMENT_POLL_SECONDS)
        if status not in ("completed", "partially_completed"):
            raise SarvamError("Sarvam could not read that document. Try a clearer photo, or a file of up to 20 pages.")
        res = client.get(f"{job}/results", timeout=60)
        if res.status_code != 200:
            raise _http_error(res, what)
        blocks = [
            block.get("text") or ""
            for document in res.json()["documents"]
            for page in document.get("pages") or []
            for block in sorted(page.get("blocks") or [], key=lambda b: b.get("reading_order") or 0)
        ]
    except httpx.HTTPError:
        raise SarvamError("Could not reach Sarvam to read your document. Please try again.")
    except (AttributeError, KeyError, TypeError, ValueError):
        raise SarvamError("Sarvam sent an answer the app could not read. Please try again.")
    finally:
        client.close()
    return "\n".join(blocks).strip()


def dictate(path: str, content_type: str, words: Sequence[str] = ()) -> str:
    """A spoken question (up to 30 seconds) as clean text, without the "umm"s and restarts."""
    data = {"mode": "codemix"}
    if words:
        data["vocabulary"] = json.dumps([{"word": w} for w in words])
    try:
        with open(path, "rb") as f:
            res = httpx.post(
                f"{BASE}/v2/dictate",
                headers={"api-subscription-key": _key()},
                files={"file": (Path(path).name, f, content_type)},
                data=data,
                timeout=60,
            )
    except httpx.HTTPError:
        raise SarvamError("Could not reach Sarvam to turn your question into text. Please try again.")
    if res.status_code != 200:
        raise _http_error(res, "your question")
    try:
        body = res.json()
        return (body.get("text") or body.get("transcript") or "").strip()
    except (AttributeError, ValueError):
        raise SarvamError("Sarvam sent an answer the app could not read. Please try again.")


def decide(state, questions: dict[str, str]) -> dict[str, float]:
    """Ask Sarvam Prism yes/no questions about `state`. Returns the chance of "yes" for each."""
    try:
        res = httpx.post(
            f"{BASE}/v2/systemone",
            headers={"api-subscription-key": _key()},
            json={
                "model": DECISION_MODEL,
                "state": state,
                "questions": {k: {"type": "noul", "instructions": q} for k, q in questions.items()},
            },
            timeout=15,
        )
    except httpx.HTTPError:
        raise SarvamError("Could not reach Sarvam to check this. Please try again.")
    if res.status_code != 200:
        raise _http_error(res, "checking this")
    try:
        answers = res.json()["answers"]
        return {k: float(answers[k]["noul"]) for k in questions}
    except (KeyError, TypeError, ValueError):
        raise SarvamError("Sarvam sent an answer the app could not read. Please try again.")


def _call_text(result: dict) -> str:
    entries = (result.get("diarized_transcript") or {}).get("entries") or []
    if entries:
        lines = []
        for e in entries:
            speaker = str(e.get("speaker_id", "")).replace("speaker_", "")
            try:
                speaker = str(int(speaker) + 1)
            except ValueError:
                pass
            text = (e.get("transcript") or "").strip()
            if text:
                lines.append(f"Speaker {speaker}: {text}")
        return "\n".join(lines)
    return (result.get("transcript") or "").strip()


def chat(
    messages: list[dict], max_tokens: int = 1500, what: str = "finding the moments", timeout: float = 90
) -> str:
    """One Sarvam 105B reply. Reasoning is off so the whole budget goes to the answer."""
    try:
        res = httpx.post(
            f"{BASE}/v1/chat/completions",
            headers={"api-subscription-key": _key()},
            json={
                "model": CHAT_MODEL,
                "messages": messages,
                "reasoning_effort": None,
                "temperature": 0.2,
                "max_tokens": max_tokens,
            },
            timeout=timeout,
        )
    except httpx.HTTPError:
        raise SarvamError(f"Could not reach Sarvam for {what}. Please try again.")
    if res.status_code != 200:
        raise _http_error(res, what)
    try:
        return res.json()["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError, ValueError):
        raise SarvamError("Sarvam sent an answer the app could not read. Please try again.")


# What people call their family. Mayura turns "Papa" into "Dad" unless the word is marked.
FAMILY_NAMES = (
    "papa", "pitaji", "abba", "appa", "nanna", "baba", "mummy", "maa", "amma", "ammi", "aai",
    "nani", "nana", "naniji", "nanaji", "dadi", "dada", "dadiji", "dadaji", "bhai", "bhaiya", "didi",
)


def _mark_names(text: str, names: Sequence[str]) -> str:
    """Put @ before family names: Mayura then keeps the word as it is."""
    words = sorted({n.strip() for n in (*FAMILY_NAMES, *names) if n.strip()}, key=len, reverse=True)
    return re.sub(rf"(?<![\w@])({'|'.join(map(re.escape, words))})(?!\w)", r"@\1", text, flags=re.IGNORECASE)


def translate(text: str, language: str, names: Sequence[str] = ()) -> str:
    """Put a short card into another language with Mayura, in everyday words, keeping family names."""
    marked = text if "@" in text else _mark_names(text, names)
    try:
        res = httpx.post(
            f"{BASE}/translate",
            headers={"api-subscription-key": _key()},
            json={
                "input": marked,
                "source_language_code": "auto",  # cards can mix languages
                "target_language_code": language,
                "model": TRANSLATE_MODEL,
                "mode": "modern-colloquial",
            },
            timeout=30,
        )
    except httpx.HTTPError:
        raise SarvamError("Could not reach Sarvam to translate the card. Please try again.")
    if res.status_code != 200:
        raise _http_error(res, "translating the card")
    try:
        translated = (res.json().get("translated_text") or "").strip()
    except (AttributeError, ValueError):
        translated = ""
    if marked != text:
        translated = re.sub(r"@\s*", "", translated)
    if not translated:
        raise SarvamError("Sarvam sent an empty translation. Please try again.")
    return translated


def speak(text: str, language: str, voice: str = SPEECH_VOICE, codec: str = "mp3") -> bytes:
    """Read a short text aloud with Bulbul v4 Flash. Returns the audio bytes; stores nothing."""
    try:
        res = httpx.post(
            f"{BASE}/text-to-speech",
            headers={"api-subscription-key": _key()},
            json={
                "text": text,
                "language_code": language,
                "model": SPEECH_MODEL,
                "speaker": voice,
                "output_audio_codec": codec,
            },
            timeout=60,
        )
    except httpx.HTTPError:
        raise SarvamError("Could not reach Sarvam to read the card aloud. Please try again.")
    if res.status_code != 200:
        raise _http_error(res, "reading the card aloud")
    try:
        audio = base64.b64decode(res.json()["audios"][0])
    except (KeyError, IndexError, TypeError, ValueError, binascii.Error):
        audio = b""
    if not audio:
        raise SarvamError("Sarvam sent no audio. Please try again.")
    return audio
