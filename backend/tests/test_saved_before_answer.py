"""The app must not say "saved" before the save is final."""

import pytest
from fastapi.testclient import TestClient

from app import db


def test_a_failed_save_is_never_reported_as_saved(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app.main import app

    with TestClient(app, raise_server_exceptions=False) as client:
        client.get("/api/people")  # start the session

        class NoCommit:
            def __init__(self):
                self._conn = connect()

            def __getattr__(self, name):
                return getattr(self._conn, name)

            def commit(self):
                raise RuntimeError("the database went away")

        connect = db.connect
        monkeypatch.setattr(db, "connect", NoCommit)
        r = client.post("/api/people", json={
            "name": "Papa", "phone": "+91 00000 00001", "call_gap_days": 3, "allowed_days": [0]})
        assert r.status_code == 500


def test_every_visit_renews_the_same_session(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    from app.main import app

    with TestClient(app) as client:
        first = client.get("/api/people").headers["set-cookie"]
        again = client.get("/api/people").headers["set-cookie"]
        assert first == again and "Max-Age=15552000" in again
        assert "Max-Age=0" in client.delete("/api/everything").headers.get_list("set-cookie")[-1]
