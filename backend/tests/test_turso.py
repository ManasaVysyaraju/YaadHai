"""The Turso connection, against a stand-in for its web API."""

import httpx
import pytest

from app import db, turso
from app.rows import _user_rows
from tests import fake_turso


@pytest.fixture
def conn(tmp_path):
    conn = fake_turso.connect(str(tmp_path / "turso.db"))
    conn.executescript(db.SCHEMA)
    yield conn
    conn.close()


def _add_papa(conn):
    user = conn.execute("INSERT INTO users (session_token_hash) VALUES (?)", ("abc",)).lastrowid
    return conn.execute(
        "INSERT INTO people (user_id, name, phone, call_gap_days, allowed_days) VALUES (?, 'Papa', '+91 00000 00001', 3, '0')",
        (user,),
    ).lastrowid


def test_rows_read_by_name_and_position(conn):
    papa = _add_papa(conn)
    row = conn.execute("SELECT id, name AS who FROM people").fetchone()
    assert (row["id"], row["who"], row[0], row.keys()) == (papa, "Papa", papa, ["id", "who"])
    with pytest.raises(IndexError):
        row["phone"]
    assert [r["who"] for r in conn.execute("SELECT name AS who FROM people")] == ["Papa"]
    assert conn.execute("SELECT * FROM people WHERE id = ?", (99,)).fetchone() is None


def test_removing_a_person_removes_their_moments(conn):
    papa = _add_papa(conn)
    conn.execute("INSERT INTO moments (person_id, text, type) VALUES (?, 'Burnt dosa', 'funny')", (papa,))
    conn.execute("DELETE FROM people WHERE id = ?", (papa,))
    assert conn.execute("SELECT COUNT(*) FROM moments").fetchone()[0] == 0


def test_an_error_undoes_the_changes(conn):
    with pytest.raises(RuntimeError):
        with conn:
            _add_papa(conn)
            raise RuntimeError
    assert conn.execute("SELECT COUNT(*) FROM people").fetchone()[0] == 0


def test_a_missing_token_is_reported(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "libsql://example.invalid")
    with pytest.raises(RuntimeError, match="AUTH_TOKEN"):
        db.connect()


def test_every_kind_of_value_survives(conn):
    row = conn.execute("SELECT ?, ?, ?, ?, ?", (None, 2**60, 1.5, "पापा", True)).fetchone()
    assert tuple(row) == (None, 2**60, 1.5, "पापा", 1)


def test_writes_take_turns_and_reads_do_not_wait(tmp_path, monkeypatch):
    one, two = (fake_turso.connect(str(tmp_path / "turns.db")) for _ in range(2))
    monkeypatch.setattr(turso, "WRITE_WAIT_SECONDS", 0.05)
    one.executescript("CREATE TABLE t (x INTEGER)")
    one.execute("INSERT INTO t VALUES (1)")
    assert two.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 0
    with pytest.raises(turso.DatabaseError, match="busy"):
        two.execute("INSERT INTO t VALUES (2)")
    one.commit()
    two.execute("INSERT INTO t VALUES (2)")
    two.close()  # closing without saving undoes it and ends its turn
    assert one.execute("SELECT COUNT(*) FROM t").fetchone()[0] == 1


def test_a_lost_database_is_an_error_and_ends_the_turn():
    def down(_request):
        raise httpx.ConnectError("no")

    conn = turso.Connection(httpx.Client(base_url="https://turso.invalid", transport=httpx.MockTransport(down)))
    with pytest.raises(turso.DatabaseError, match="Could not reach"):
        conn.execute("DELETE FROM t")
    with pytest.raises(turso.DatabaseError, match="not saved"):
        conn.commit()
    assert not turso._write_turn.locked()


def test_a_screen_reads_its_family_in_one_trip(conn):
    _add_papa(conn)
    conn.commit()
    server = conn._client._transport.handler
    before = server.trips
    people, moments, nudges, allow = _user_rows(conn, 1)
    assert ([p["name"] for p in people], moments, nudges, allow) == (["Papa"], [], [], False)
    assert server.trips == before + 1
