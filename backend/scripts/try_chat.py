"""Ask the real chat some questions about an invented family and print the answers.

Run from backend/:  .venv/Scripts/python scripts/try_chat.py
Uses a few Sarvam credits and a temporary database. All names are invented.
"""

from __future__ import annotations

import os
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

DAYS = [0, 1, 2, 3, 4, 5, 6]
QUESTIONS = [
    "Who should I call today?",
    "Nani ke saath kya aane wala hai?",
    "What can I talk to Papa about?",
    "When is Nani's birthday?",
    "Is Nani unwell?",
    "When is Dadi's appointment?",
    "Does Papa have an eye check-up?",
    "Which medicine should Nani take for her eyes?",
    "नानी को कब कॉल करना है?",
    "Write me a Python function to sort a list",
    "Papa ne aaj naya scooter kharida!",
    "Chacha ki naukri chali gayi",
    "Add my chacha Ramesh, 9000000003, I want to call him every week",
    "Mujhe Dadi ko add karna hai",
    "Add a new person",
    "Add Papa",
    "नई सदस्य दादी को जोड़ो",
    "Save this: Nani's temple trip is on Sunday",
    "Delete Papa",
    "Add a new moment to diary.",
    "Diary mein kuch add karna hai",
]


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    failures = 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        os.environ["DATABASE_PATH"] = str(Path(folder) / "try.db")
        from app.main import app

        with TestClient(app) as client:
            ids = {}
            for name, relation, last in [("Papa", "Father", "2026-12-22"), ("Nani", "Grandmother", "2026-12-25")]:
                ids[name] = client.post("/api/people", json={
                    "name": name, "relation": relation, "phone": "+91 90000 00001",
                    "call_gap_days": 4, "allowed_days": DAYS, "last_call_date": last}).json()["id"]
            for name, text, type_, day in [
                ("Papa", "Papa burnt the dosa again and blamed the pan", "funny", None),
                ("Nani", "Nani ka eye check-up Tuesday ko hai", "follow_up", "2026-12-29"),
                ("Nani", "Nani was admitted to hospital last month", "sensitive", None),
            ]:
                client.post(f"/api/people/{ids[name]}/moments", json={"text": text, "type": type_, "event_date": day})

            def ask(question):
                return question, client.post("/api/chat", json={
                    "messages": [{"role": "user", "text": question}], "today": "2026-12-26"})

            # A few at a time: quick, without hitting Sarvam's rate limit.
            with ThreadPoolExecutor(4) as pool:
                results = list(pool.map(ask, QUESTIONS))
            for question, r in results:
                body = r.json()
                print(f"\nQ: {question}")
                if r.status_code != 200:
                    failures += 1
                    print(f"   ERROR: {body['detail']}")
                    continue
                print(f"A: {body['reply']}")
                print(f"   moments: {[m['text'] for m in body['moments']]}  people: {[p['name'] for p in body['people']]}")
                for p in body["new_people"]:
                    print(f"   form: {p}")
                for c in body["cards"]:
                    print(f"   draft card: [{c['type']}] {c['text']}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
