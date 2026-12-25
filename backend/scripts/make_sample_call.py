"""Make an invented two-person Hinglish "phone call" with Bulbul v4 Flash.

Run from backend/:
  .venv/Scripts/python scripts/make_sample_call.py "C:/Users/<you>/Downloads/yaadhai-sample-call.wav"

Everyone in it is invented. Uses a few Sarvam credits. Save it outside the repo
(audio files are also ignored by git).
"""

from __future__ import annotations

import base64
import io
import sys
import wave
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import db  # noqa: E402,F401  (loads .env)
from app import sarvam  # noqa: E402

MEERA = "simran_en_customer"
PAPA = "shubh_enhi_ads"

# An invented call: Meera (in Bengaluru) talks to her Papa.
LINES = [
    (PAPA, "Hello beta! Kaisi ho? Khana kha liya?"),
    (MEERA, "Haan Papa, kha liya. Aap batao, ghar pe sab kaisa hai?"),
    (PAPA, "Sab badhiya. Bas aaj subah maine phir dosa jala diya. Tawa hi kharab hai, main kya karun!"),
    (MEERA, "Papa, har baar tawa ki galti hoti hai kya? Haha."),
    (PAPA, "Arre sach mein! Aur sun, Nani ka eye check-up Tuesday ko hai. Yaad se unko phone karna."),
    (MEERA, "Haan pakka, Tuesday ke baad unse poochungi kaisa raha."),
    (PAPA, "Aur tumhari mummy ne tumhare liye last laddoo bacha ke rakha hai. Kisi ko chhoone nahi de rahi."),
    (MEERA, "Aww, Mummy ko bolna main jaldi aaungi. Chalo Papa, abhi meeting hai, baad mein baat karte hain."),
    (PAPA, "Theek hai beta, apna dhyan rakhna. Bye!"),
]


def speak(client: httpx.Client, text: str, speaker: str) -> bytes:
    res = client.post(
        f"{sarvam.BASE}/text-to-speech",
        json={"text": text, "language_code": "hi-IN", "model": "bulbul:v4-flash", "speaker": speaker},
    )
    if res.status_code != 200:
        raise SystemExit(f"Bulbul failed (HTTP {res.status_code}): {res.text[:200]}")
    return base64.b64decode(res.json()["audios"][0])


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    out_path = Path(sys.argv[1]).resolve()
    repo = Path(__file__).resolve().parents[2]
    if repo in out_path.parents:
        print("Please save the sample outside the repo folder.")
        return 2

    params = None
    frames = []
    with httpx.Client(headers={"api-subscription-key": sarvam._key()}, timeout=60) as client:
        for i, (speaker, text) in enumerate(LINES, 1):
            print(f"  line {i}/{len(LINES)}")
            with wave.open(io.BytesIO(speak(client, text, speaker))) as w:
                p = (w.getnchannels(), w.getsampwidth(), w.getframerate())
                if params is None:
                    params = p
                elif p != params:
                    raise SystemExit(f"Voices returned different audio formats: {params} vs {p}")
                frames.append(w.readframes(w.getnframes()))

    channels, width, rate = params
    pause = b"\x00" * int(rate * 0.6) * width * channels  # a short gap between turns
    with wave.open(str(out_path), "wb") as out:
        out.setnchannels(channels)
        out.setsampwidth(width)
        out.setframerate(rate)
        out.writeframes(pause.join(frames))
    seconds = sum(len(f) for f in frames) / (rate * width * channels)
    print(f"Saved {out_path} (about {seconds:.0f} seconds). Everyone in it is invented.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
