"""Make one test call each to Bulbul v4 Flash, Saaras v4 and Sarvam 105B.

Run from backend/:  .venv/Scripts/python scripts/sarvam_check.py

Reads SARVAM_API_KEY from the project .env and never prints it.
The audio from Bulbul is fed to Saaras, so no recording is needed. The audio
file is deleted right after transcription, even if a step fails.

Docs checked (Dec 25, 2026):
  https://docs.sarvam.ai/api-reference/text-to-speech/convert
  https://docs.sarvam.ai/api-reference/speech-to-text/transcribe
  https://docs.sarvam.ai/api-reference/chat/chat-completions-v1
"""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from pathlib import Path

import httpx
from dotenv import load_dotenv

BASE = "https://api.sarvam.ai"
TIMEOUT = 60.0

# Invented sample line. No real family details.
SAMPLE_TEXT = "Papa ne aaj phir dosa jala diya aur pan ko blame kiya."


def headers() -> dict:
    load_dotenv(Path(__file__).resolve().parents[2] / ".env")
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if not key:
        sys.exit("SARVAM_API_KEY is missing. Add it to .env (see .env.example).")
    return {"api-subscription-key": key}


def describe_error(res: httpx.Response) -> str:
    try:
        err = res.json().get("error", {})
        return f"HTTP {res.status_code}: {err.get('message') or res.text[:200]}"
    except ValueError:
        return f"HTTP {res.status_code}: {res.text[:200]}"


def check_bulbul(client: httpx.Client) -> bytes:
    res = client.post(
        f"{BASE}/text-to-speech",
        json={
            "text": SAMPLE_TEXT,
            "language_code": "hi-IN",
            "model": "bulbul:v4-flash",
            "speaker": "shubh_enhi_ads",
        },
    )
    if res.status_code != 200:
        raise RuntimeError(describe_error(res))
    audios = res.json().get("audios") or []
    if not audios:
        raise RuntimeError("No audio in the response.")
    audio = base64.b64decode(audios[0])
    print(f"PASS  Bulbul v4 Flash: {len(audio):,} bytes of audio")
    return audio


def check_saaras(client: httpx.Client, audio: bytes) -> str:
    fd, path = tempfile.mkstemp(suffix=".wav")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(audio)
        with open(path, "rb") as f:
            res = client.post(
                f"{BASE}/speech-to-text",
                files={"file": ("sample.wav", f, "audio/wav")},
                data={"model": "saaras:v4", "mode": "codemix", "language_code": "unknown"},
            )
    finally:
        os.remove(path)  # delete audio right after transcription, always
    if res.status_code != 200:
        raise RuntimeError(describe_error(res))
    transcript = res.json().get("transcript", "")
    print(f"PASS  Saaras v4 (codemix): {transcript!r}")
    return transcript


def check_105b(client: httpx.Client) -> str:
    res = client.post(
        f"{BASE}/v1/chat/completions",
        json={
            "model": "sarvam-105b",
            "messages": [
                {"role": "system", "content": "Reply with one short, friendly sentence."},
                {"role": "user", "content": "Say hello to a student who lives away from home."},
            ],
            "reasoning_effort": None,
            "max_tokens": 200,
        },
    )
    if res.status_code != 200:
        raise RuntimeError(describe_error(res))
    content = res.json()["choices"][0]["message"].get("content") or ""
    if not content.strip():
        raise RuntimeError("Empty reply.")
    print(f"PASS  Sarvam 105B: {content.strip()!r}")
    return content


def main() -> int:
    # Transcripts can be in Devanagari; the Windows console needs UTF-8 to print them.
    sys.stdout.reconfigure(encoding="utf-8")
    failures = 0
    with httpx.Client(headers=headers(), timeout=TIMEOUT) as client:
        audio = None
        try:
            audio = check_bulbul(client)
        except Exception as e:  # noqa: BLE001 - report and keep going
            failures += 1
            print(f"FAIL  Bulbul v4 Flash: {e}")

        if audio is None:
            failures += 1
            print("SKIP  Saaras v4: needs the Bulbul audio")
        else:
            try:
                check_saaras(client, audio)
            except Exception as e:  # noqa: BLE001
                failures += 1
                print(f"FAIL  Saaras v4: {e}")

        try:
            check_105b(client)
        except Exception as e:  # noqa: BLE001
            failures += 1
            print(f"FAIL  Sarvam 105B: {e}")

    print("All three calls worked." if failures == 0 else f"{failures} check(s) did not pass.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
