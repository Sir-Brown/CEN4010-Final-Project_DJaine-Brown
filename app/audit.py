"""Outcome & Audit Record: append-only log of every consequential action (NFR-9, FR-9)."""
from . import clock


def log(conn, actor, action, item_id=None, request_id=None,
        prior=None, new=None, detail=None, commit=True):
    conn.execute(
        "INSERT INTO audit (ts, actor, action, item_id, request_id, prior, new, detail)"
        " VALUES (?,?,?,?,?,?,?,?)",
        (clock.now().isoformat(timespec="seconds"), actor, action, item_id,
         request_id, None if prior is None else str(prior),
         None if new is None else str(new), detail),
    )
    if commit:
        conn.commit()


def history(conn, item_id):
    """Chronological history of one item (FR-9)."""
    return conn.execute(
        "SELECT * FROM audit WHERE item_id = ? ORDER BY id", (item_id,)
    ).fetchall()


def all_entries(conn, limit=200):
    return conn.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
