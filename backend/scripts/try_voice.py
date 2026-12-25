"""Translate one invented card with Mayura and speak it with Bulbul, in every language.

Run from backend/:  .venv/Scripts/python scripts/try_voice.py
Uses a few Sarvam credits. Saves nothing: the audio is only measured.
"""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import get_args

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402,F401  (loads .env)
from app import sarvam  # noqa: E402
from app.voice_api import Language  # noqa: E402

CARD = "Papa burnt the dosa again and blamed the pan."


def check(language: str) -> tuple[bool, str]:
    try:
        text = CARD if language == "en-IN" else sarvam.translate(CARD, language)
        audio = sarvam.speak(text, language)
        return True, f"PASS  {language}  {len(audio):>7,} bytes  {text}"
    except sarvam.SarvamError as e:
        return False, f"FAIL  {language}  {e}"


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(check, ["en-IN", *get_args(Language)]))
    for _, line in results:
        print(line)
    return 0 if all(ok for ok, _ in results) else 1


if __name__ == "__main__":
    sys.exit(main())
