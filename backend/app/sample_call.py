"""An invented phone call, so anyone can try the app without a recording of their own.

Bulbul speaks the lines below. The result is one WAV next to the database, made once
and ignored by git. It goes through the same Sarvam steps as a visitor's own upload.
"""

from __future__ import annotations

import io
import os
import threading
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import sarvam
from .db import BACKEND_DIR

AUDIO_PATH = BACKEND_DIR / "sample-call.wav"
PAUSE_SECONDS = 0.6

VOICES = {"Meera": "simran_en_customer", "Papa": "shubh_enhi_ads"}

# Everyone here is invented. Meera, in Bengaluru, talks to her Papa.
LINES = [
    ("Papa", "Hello beta! Kaisi ho? Khana kha liya?"),
    ("Meera", "Haan Papa, kha liya. Aap batao, ghar pe sab kaisa hai?"),
    ("Papa", "Sab badhiya. Bas aaj subah maine phir dosa jala diya. Tawa hi kharab hai, main kya karun!"),
    ("Meera", "Papa, har baar tawa ki galti hoti hai kya? Haha."),
    ("Papa", "Arre sach mein! Aur sun, Nani ki aankhon ka check-up Tuesday ko hai. Yaad se unko phone karna."),
    ("Meera", "Haan pakka, Tuesday ke baad unse poochungi kaisa raha."),
    ("Papa", "Aur tumhari mummy ne tumhare liye last laddoo bacha ke rakha hai. Kisi ko chhoone nahi de rahi."),
    ("Meera", "Aww, Mummy ko bolna main jaldi aaungi. Chalo Papa, abhi meeting hai, baad mein baat karte hain."),
    ("Papa", "Theek hai beta, apna dhyan rakhna. Bye!"),
]

_lock = threading.Lock()


def _join(clips: list[bytes]) -> bytes:
    """Put the spoken lines into one WAV with a short gap between turns."""
    params, frames = None, []
    for clip in clips:
        with wave.open(io.BytesIO(clip)) as w:
            found = (w.getnchannels(), w.getsampwidth(), w.getframerate())
            if found != (params or found):
                raise sarvam.SarvamError("The sample voices came back in different formats. Please try again.")
            params = found
            frames.append(w.readframes(w.getnframes()))
    channels, width, rate = params
    pause = b"\x00" * (int(rate * PAUSE_SECONDS) * width * channels)
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(pause.join(frames))
    return out.getvalue()


def audio_path() -> Path:
    """The sample recording, made on first use."""
    with _lock:  # two visitors at once should not make it twice
        if not AUDIO_PATH.exists():
            with ThreadPoolExecutor(max_workers=3) as pool:
                clips = list(
                    pool.map(lambda line: sarvam.speak(line[1], "hi-IN", VOICES[line[0]], "wav"), LINES)
                )
            unfinished = AUDIO_PATH.with_suffix(".part")
            unfinished.write_bytes(_join(clips))
            os.replace(unfinished, AUDIO_PATH)
    return AUDIO_PATH
