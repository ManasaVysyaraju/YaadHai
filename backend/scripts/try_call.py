"""Run a call recording through the Batch API and print the draft cards.

Run from backend/:
  .venv/Scripts/python scripts/try_call.py "C:/path/outside/the/repo/call.m4a"
  .venv/Scripts/python scripts/try_call.py --sample     (an invented sample made with Bulbul)

Uses Sarvam credits. Saves nothing: the transcript is only printed, and the
sample audio is deleted when the script ends. Keep real recordings outside the repo.
"""

from __future__ import annotations

import base64
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402,F401  (loads .env)
from app import notes, sarvam  # noqa: E402

PEOPLE = [
    {"id": 1, "name": "Papa", "relation": "Father"},
    {"id": 2, "name": "Nani", "relation": "Grandmother"},
    {"id": 3, "name": "Mummy", "relation": "Mother"},
]
SAMPLE = (
    "Haan beta, sab theek hai. Papa ne aaj phir dosa jala diya aur pan ko blame kiya. "
    "Aur sun, Nani ka eye check-up Tuesday ko hai, yaad se phone karna."
)


def make_sample(folder: str) -> str:
    res = httpx.post(
        f"{sarvam.BASE}/text-to-speech",
        headers={"api-subscription-key": sarvam._key()},
        json={"text": SAMPLE, "language_code": "hi-IN", "model": "bulbul:v4-flash",
              "speaker": "shubh_enhi_ads"},
        timeout=60,
    )
    res.raise_for_status()
    path = os.path.join(folder, "call.wav")
    with open(path, "wb") as f:
        f.write(base64.b64decode(res.json()["audios"][0]))
    return path


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    folder = tempfile.mkdtemp(prefix="yh-try-")
    try:
        if sys.argv[1] == "--sample":
            path = make_sample(folder)
            print("Made an invented sample call with Bulbul.")
        else:
            path = sys.argv[1]
            repo = Path(__file__).resolve().parents[2]
            if repo in Path(path).resolve().parents:
                print("Please keep real recordings outside the repo folder.")
                return 2
        print("Sending to the Saaras Batch API (this can take a few minutes)...")
        transcript = sarvam.transcribe_call(path, ["Papa", "Nani", "Mummy"])
        print(f"\nTranscript:\n{transcript}\n")
        cards = notes.find_moments(transcript, date.today(), PEOPLE)
        print("Cards:" if cards else "No cards found.")
        for c in cards:
            who = next((p["name"] for p in PEOPLE if p["id"] == c["person_id"]), "?")
            print(f"  - [{c['type']}] {who}: {c['text']}"
                  f"{'  on ' + c['event_date'] if c['event_date'] else ''}")
        return 0
    except sarvam.SarvamError as e:
        print(f"ERROR: {e}")
        return 1
    finally:
        for f in Path(folder).glob("*"):
            f.unlink()
        os.rmdir(folder)


if __name__ == "__main__":
    sys.exit(main())
