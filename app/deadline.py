"""Deadline & SLA Monitor (FR-7).

Raises an overdue flag when due_date has passed and the item is not resolved.
It never changes owner or status. The in-app flag is set first and
independently; a failed notification is logged but cannot hide the flag.
"""
from . import audit, clock, store


def scan(conn, notifier=None):
    """Flag overdue items. Returns the list of item ids newly flagged."""
    today = clock.today().isoformat()
    rows = conn.execute(
        "SELECT * FROM items WHERE status != 'resolved' AND due_date IS NOT NULL"
        " AND due_date < ? AND overdue = 0", (today,)
    ).fetchall()
    flagged = []
    for item in rows:
        store.set_overdue_flag(conn, item["id"], True)       # visibility first
        audit.log(conn, "deadline-monitor", "overdue_flagged", item_id=item["id"],
                  request_id=item["request_id"], detail=f"due {item['due_date']}", commit=False)
        conn.commit()
        flagged.append(item["id"])
        if notifier is not None:
            recipient = item["owner"] or _head_of(conn, item["owner_department"])
            try:
                notifier.send(recipient, f"Item {item['id']} '{item['title']}' is overdue")
            except Exception as exc:  # notification is best-effort by design
                audit.log(conn, "deadline-monitor", "notification_failed", item_id=item["id"],
                          request_id=item["request_id"], detail=str(exc))
    return flagged


def _head_of(conn, department):
    heads = store.heads_of(conn, department)
    return heads[0]["username"] if heads else "unassigned"
