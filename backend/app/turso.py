"""Lets the app use a Turso database exactly as it uses sqlite3.

Turso speaks SQLite over HTTPS. This sends each query to its web API and gives the
answers the same shape as sqlite3, so the rest of the app does not know the difference.
Docs: https://docs.turso.tech/sdk/http/reference (checked Dec 28, 2026)
"""

from __future__ import annotations

import base64
import threading
from typing import Any, Iterator, Optional, Sequence

import httpx

WRITE_WAIT_SECONDS = 20


class DatabaseError(Exception):
    pass


class Row(tuple):
    """A result row that can be read by position or by column name, like sqlite3.Row."""

    _names: tuple[str, ...]

    def __new__(cls, values: Sequence[Any], names: tuple[str, ...]) -> "Row":
        row = super().__new__(cls, values)
        row._names = names
        return row

    def __getitem__(self, key):
        if isinstance(key, str):
            try:
                return super().__getitem__(self._names.index(key))
            except ValueError:
                raise IndexError(f"No column named {key}") from None
        return super().__getitem__(key)

    def keys(self) -> list[str]:
        return list(self._names)


class Cursor:
    def __init__(self, result: dict) -> None:
        names = tuple(column["name"] for column in result["cols"])
        self._rows = [Row([_from_wire(v) for v in values], names) for values in result["rows"]]
        self._next = 0
        self.rowcount = result["affected_row_count"]
        self.lastrowid = int(result["last_insert_rowid"] or 0)

    def fetchone(self) -> Optional[Row]:
        if self._next >= len(self._rows):
            return None
        self._next += 1
        return self._rows[self._next - 1]

    def fetchall(self) -> list[Row]:
        rest, self._next = self._rows[self._next :], len(self._rows)
        return rest

    def __iter__(self) -> Iterator[Row]:
        return iter(self.fetchall())


def _to_wire(value: Any) -> dict:
    if value is None:
        return {"type": "null"}
    if isinstance(value, int):  # also True and False
        return {"type": "integer", "value": str(int(value))}
    if isinstance(value, float):
        return {"type": "float", "value": value}
    if isinstance(value, bytes):
        return {"type": "blob", "base64": base64.b64encode(value).decode("ascii")}
    return {"type": "text", "value": str(value)}


def _from_wire(value: dict) -> Any:
    kind = value["type"]
    if kind == "null":
        return None
    if kind == "integer":
        return int(value["value"])
    if kind == "blob":
        return base64.b64decode(value["base64"])
    return value["value"]


def _run(sql: str, params: Sequence[Any] = ()) -> dict:
    return {"type": "execute", "stmt": {"sql": sql, "args": [_to_wire(p) for p in params]}}


# One write at a time: this app is the only writer, so waiting here is simpler than being refused there.
_write_turn = threading.Lock()


class Connection:
    """Reads go out on their own. The first write opens a transaction that lasts until commit or rollback."""

    def __init__(self, client: httpx.Client) -> None:
        self._client = client
        self._baton: Optional[str] = None  # Turso's ticket for the open transaction
        self._writing = False

    def _send(self, requests: list[dict]) -> list[dict]:
        try:
            res = self._client.post("/v2/pipeline", json={"baton": self._baton, "requests": requests})
        except httpx.HTTPError as e:
            raise DatabaseError(f"Could not reach the database: {type(e).__name__}") from None
        if res.status_code != 200:
            raise DatabaseError(f"The database refused the request (error {res.status_code}).")
        body = res.json()
        self._baton = body.get("baton")
        for result in body["results"]:
            if result["type"] == "error":
                raise DatabaseError(result["error"]["message"])
        return [r["response"]["result"] for r in body["results"] if r["response"]["type"] == "execute"]

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Cursor:
        return self.execute_all([(sql, params)])[0]

    def execute_all(self, statements: Sequence[tuple[str, Sequence[Any]]]) -> list[Cursor]:
        """Several statements in one trip."""
        requests = [_run(sql, params) for sql, params in statements]
        reads_only = all(sql.split(None, 1)[0].upper() in ("SELECT", "PRAGMA") for sql, _ in statements)
        if self._writing:
            results = self._send(requests)
        elif reads_only:
            results = self._send([*requests, {"type": "close"}])
        else:
            if not _write_turn.acquire(timeout=WRITE_WAIT_SECONDS):
                raise DatabaseError("The database is busy. Please try again.")
            self._writing = True
            results = self._send([_run("BEGIN IMMEDIATE"), *requests])[1:]
        return [Cursor(r) for r in results]

    def executescript(self, sql: str) -> None:
        self.commit()
        self._send([{"type": "sequence", "sql": sql}, {"type": "close"}])

    def _finish(self, word: str) -> None:
        if not self._writing:
            return
        try:
            if self._baton:
                self._send([_run(word), {"type": "close"}])
            elif word == "COMMIT":
                raise DatabaseError("The changes were not saved. Please try again.")
        finally:
            self._baton = None
            self._writing = False
            _write_turn.release()

    def commit(self) -> None:
        self._finish("COMMIT")

    def rollback(self) -> None:
        try:
            self._finish("ROLLBACK")
        except DatabaseError:
            pass  # Turso drops an unfinished transaction by itself

    def close(self) -> None:
        self.rollback()

    def __enter__(self) -> "Connection":
        return self

    def __exit__(self, exc_type, *_rest) -> None:
        if exc_type is None:
            self.commit()
        else:
            self.rollback()


_clients: dict[tuple[str, str], httpx.Client] = {}
_clients_lock = threading.Lock()


def connect(url: str, token: str) -> Connection:
    """Requests share one pool of open web connections, but never a transaction."""
    with _clients_lock:
        client = _clients.get((url, token))
        if client is None:
            client = _clients[(url, token)] = httpx.Client(
                base_url=url.replace("libsql://", "https://", 1),
                headers={"Authorization": f"Bearer {token}"},
                timeout=20,
                # Retries cover only a failed connect, so no statement can run twice.
                transport=httpx.HTTPTransport(retries=2, limits=httpx.Limits(keepalive_expiry=60)),
            )
    return Connection(client)
