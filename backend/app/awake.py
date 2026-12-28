"""Keep the free Render server from falling asleep, so nobody waits for it to wake up.

Render sleeps a free service after 15 minutes without a visit. While the app is
running it visits its own public address, which Render provides. Elsewhere this does nothing.
"""

from __future__ import annotations

import os
import threading
import time

import httpx

EVERY_SECONDS = 10 * 60


def _visit_forever(url: str) -> None:
    while True:
        time.sleep(EVERY_SECONDS)
        try:
            httpx.get(url, timeout=30)
        except httpx.HTTPError:
            pass  # try again next time


def keep_awake() -> bool:
    url = os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
    if not url:
        return False
    threading.Thread(target=_visit_forever, args=(f"{url}/api/health",), daemon=True).start()
    return True
