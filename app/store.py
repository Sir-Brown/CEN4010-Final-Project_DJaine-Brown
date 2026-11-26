"""Request Record & State Store.

The single authoritative record of requests and items. Two kinds of status
writes exist on purpose:

* ``hold_status``: restrictive states (conflicting, pending review). Any
  service may call it, because it can only slow work down and ask a human to look.
* ``set_status``: any status, including verified/resolved. It requires a
  token that only the Review Workbench registers (see ``review.py``), so the
  Workflow Orchestrator has no callable path to a final status (NFR-7, NFR-8).
"""
from . import clock
from .constants import HOLD_STATUSES, STATUSES
from .errors import AuthorityViolation, ValidationError

_status_writer_token = None


def register_status_writer(token) -> None:
    """Called once, by the Review Workbench module at import time."""
    global _status_writer_token
    if _status_writer_token is not None:
        raise RuntimeError("status writer already registered")
    _status_writer_token = token


# ---- reads -----------------------------------------------------------------
def get_user(conn, username):
    return conn.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()


def user_departments(conn, user_id):
    rows = conn.execute(
        "SELECT department FROM user_departments WHERE user_id = ?", (user_id,)
    ).fetchall()
    return {r["department"] for r in rows}


def heads_of(conn, department):
    return conn.execute(
        "SELECT u.* FROM users u JOIN user_departments d ON d.user_id = u.id"
        " WHERE u.role = 'dept_head' AND d.department = ? ORDER BY u.username",
        (department,),
    ).fetchall()


def get_item(conn, item_id):
    return conn.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()


def get_request(conn, request_id):
    return conn.execute("SELECT * FROM requests WHERE id = ?", (request_id,)).fetchone()


def request_departments(conn, request_id):
    rows = conn.execute(
        "SELECT department FROM request_departments WHERE request_id = ? ORDER BY department",
        (request_id,),
    ).fetchall()
    return [r["department"] for r in rows]


def all_requests(conn):
    return conn.execute("SELECT * FROM requests ORDER BY id").fetchall()


def items_of_request(conn, request_id):
    return conn.execute(
        "SELECT * FROM items WHERE request_id = ? ORDER BY id", (request_id,)
    ).fetchall()


def candidates_of(conn, item_id):
    return conn.execute(
        "SELECT * FROM candidates WHERE item_id = ? ORDER BY id", (item_id,)
    ).fetchall()


def conflicts_of(conn, item_id):
    return conn.execute(
        "SELECT * FROM conflicts WHERE item_id = ? ORDER BY id", (item_id,)
    ).fetchall()


# ---- writes ----------------------------------------------------------------
def create_request(conn, title, departments):
    cur = conn.execute(
        "INSERT INTO requests (title, created_at) VALUES (?,?)",
        (title, clock.now().isoformat(timespec="seconds")),
    )
    rid = cur.lastrowid
    for d in departments:
        conn.execute(
            "INSERT INTO request_departments (request_id, department) VALUES (?,?)", (rid, d)
        )
    return rid


def insert_item(conn, **f):
    cols = ", ".join(f)
    marks = ", ".join("?" for _ in f)
    cur = conn.execute(f"INSERT INTO items ({cols}) VALUES ({marks})", tuple(f.values()))
    return cur.lastrowid


def touch(conn, item_id):
    conn.execute("UPDATE items SET version = version + 1 WHERE id = ?", (item_id,))


def update_fields(conn, item_id, **fields):
    sets = ", ".join(f"{k} = ?" for k in fields)
    conn.execute(f"UPDATE items SET {sets}, version = version + 1 WHERE id = ?",
                 (*fields.values(), item_id))


def hold_status(conn, item_id, status):
    if status not in HOLD_STATUSES:
        raise AuthorityViolation(f"'{status}' cannot be set by rule; only a human review may set it")
    conn.execute("UPDATE items SET status = ?, version = version + 1 WHERE id = ?",
                 (status, item_id))


def set_status(conn, item_id, status, token):
    if _status_writer_token is None or token is not _status_writer_token:
        raise AuthorityViolation("only the Review Workbench may set a final status")
    if status not in STATUSES:
        raise ValidationError(f"unknown status '{status}'")
    conn.execute("UPDATE items SET status = ?, version = version + 1 WHERE id = ?",
                 (status, item_id))


def set_overdue_flag(conn, item_id, flag):
    # A display flag, not a status; deliberately does not bump the review version.
    conn.execute("UPDATE items SET overdue = ? WHERE id = ?", (1 if flag else 0, item_id))


def add_candidate(conn, item_id, kind, value, note, confidence, label):
    exists = conn.execute(
        "SELECT 1 FROM candidates WHERE item_id=? AND kind=? AND value=? AND state='open'",
        (item_id, kind, str(value)),
    ).fetchone()
    if exists:
        return None
    cur = conn.execute(
        "INSERT INTO candidates (item_id, kind, value, note, confidence, label, created_at)"
        " VALUES (?,?,?,?,?,?,?)",
        (item_id, kind, str(value), note, confidence, label,
         clock.now().isoformat(timespec="seconds")),
    )
    return cur.lastrowid


def add_conflict(conn, item_id, field, existing, incoming, channel, timestamp):
    conn.execute(
        "INSERT INTO conflicts (item_id, field, existing_value, incoming_value,"
        " incoming_channel, incoming_timestamp, created_at) VALUES (?,?,?,?,?,?,?)",
        (item_id, field, existing, incoming, channel, timestamp,
         clock.now().isoformat(timespec="seconds")),
    )
