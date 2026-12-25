"""Run five invented Hinglish notes through the real Sarvam 105B and print the cards.

Run from backend/:  .venv/Scripts/python scripts/try_notes.py
Uses a few Sarvam credits. Saves nothing. All names are invented.
"""

from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402  (loads .env)
from app import notes, sarvam  # noqa: E402

TODAY = date(2026, 12, 26)
PEOPLE = [
    {"id": 1, "name": "Papa", "relation": "Father"},
    {"id": 2, "name": "Nani", "relation": "Grandmother"},
    {"id": 3, "name": "Mummy", "relation": "Mother"},
]
NOTES = {
    "demo (funny + dated follow-up)":
        "Papa ne aaj phir dosa jala diya aur pan ko blame kiya. Aur Nani ka eye check-up Tuesday ko hai.",
    "sad":
        "Nani ki tabiyat theek nahi hai, kal raat hospital mein admit hui thi. Doctor ne kaha rest karna hai.",
    "two people":
        "Mummy ne mere liye last laddoo bachake rakha. Aur Papa 29 tarikh ko Pune ja rahe hain office ke kaam se.",
    "nothing much":
        "Haan bas normal baat hui, sab theek hai, khana kha liya, bye.",
    "unclear person and date":
        "Woh next week shaadi ke liye aa rahe hain. Kal unhone naya gaana gaaya, sab hans pade.",
}

EXPECT = {
    "demo (funny + dated follow-up)": "a funny Papa card, and a Nani follow-up on 2026-12-29",
    "sad": "a sensitive Nani card",
    "two people": "a sweet Mummy card, and a Papa follow-up on 2026-12-29",
    "nothing much": "no cards",
    "unclear person and date": "cards flagged to ask who and when",
}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    failures = 0
    for label, text in NOTES.items():
        print(f"\n=== {label}\n    said: {text}\n    want: {EXPECT[label]}")
        try:
            cards = notes.find_moments(text, TODAY, PEOPLE, default_person_id=None)
        except sarvam.SarvamError as e:
            failures += 1
            print(f"    ERROR: {e}")
            continue
        if not cards:
            print("    (no cards)")
        for c in cards:
            who = next((p["name"] for p in PEOPLE if p["id"] == c["person_id"]), None)
            flags = []
            if c["person_unclear"]:
                flags.append(f"ask who (heard {c['person_said']!r})")
            if c["date_unclear"]:
                flags.append(f"ask when (heard {c['when_said']!r})")
            print(f"    - [{c['type']}] {who or '?'}: {c['text']}"
                  f"{'  on ' + c['event_date'] if c['event_date'] else ''}"
                  f"{'  -> ' + ', '.join(flags) if flags else ''}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
