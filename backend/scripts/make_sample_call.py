"""Make the invented sample call with Bulbul v4 Flash, unless it is already there.

Run from backend/:
  .venv/Scripts/python scripts/make_sample_call.py

Everyone in it is invented. Uses a few Sarvam credits. The file is ignored by git.
The app also makes it on first use; running this at deploy time saves that wait.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import sample_call, sarvam  # noqa: E402


def main() -> int:
    try:
        print(f"Sample call ready: {sample_call.audio_path()}")
    except sarvam.SarvamError as e:
        print(f"Could not make the sample call: {e}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
