"""Turso's web API, played by a local SQLite file, so no test needs the internet."""

import json
import sqlite3
import uuid

import httpx

from app import turso


def _wire(v):
    return turso._to_wire(v)


class FakeTurso:
    def __init__(self, path: str) -> None:
        self.path, self.open, self.trips = path, {}, 0

    def _open(self):
        conn = sqlite3.connect(self.path, isolation_level=None, check_same_thread=False)
        conn.execute("PRAGMA foreign_keys = ON")
        return conn

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.trips += 1
        body = json.loads(request.content)
        conn = self.open.pop(body["baton"]) if body["baton"] else self._open()
        results, closed = [], False
        for r in body["requests"]:
            try:
                if r["type"] == "close":
                    closed = True
                    results.append({"type": "ok", "response": {"type": "close"}})
                elif r["type"] == "sequence":
                    conn.executescript(r["sql"])
                    results.append({"type": "ok", "response": {"type": "sequence"}})
                else:
                    cur = conn.execute(r["stmt"]["sql"], [turso._from_wire(a) for a in r["stmt"]["args"]])
                    results.append({"type": "ok", "response": {"type": "execute", "result": {
                        "cols": [{"name": c[0]} for c in cur.description or ()],
                        "rows": [[_wire(v) for v in row] for row in cur.fetchall()],
                        "affected_row_count": max(cur.rowcount, 0),
                        "last_insert_rowid": str(cur.lastrowid) if cur.lastrowid else None}}})
            except sqlite3.Error as e:
                results.append({"type": "error", "error": {"message": str(e)}})
        baton = None
        if closed:
            conn.close()
        else:
            baton = uuid.uuid4().hex
            self.open[baton] = conn
        return httpx.Response(200, json={"baton": baton, "base_url": None, "results": results})


def connect(path: str) -> turso.Connection:
    return turso.Connection(httpx.Client(base_url="https://turso.invalid", transport=httpx.MockTransport(FakeTurso(path))))
