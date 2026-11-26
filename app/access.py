"""Identity & Access Control: deny by default (FR-8, NFR-1).

Rules:
* admin (Church Administrator): coordinates all departments.
* staff / dept_head: only requests tagged with one of their departments.
* apostle: only items routed to the Apostolic queue.
Every denial is written to the audit record with who, what, and when.
"""
from . import audit, store
from .constants import QUEUE_APOSTOLIC
from .errors import AccessDenied, NotFound


def can_access_request(conn, user, request_id) -> bool:
    if user["role"] == "admin":
        return True
    if user["role"] == "apostle":
        row = conn.execute(
            "SELECT 1 FROM items WHERE request_id = ? AND queue = ?",
            (request_id, QUEUE_APOSTOLIC),
        ).fetchone()
        return row is not None
    mine = store.user_departments(conn, user["id"])
    return bool(mine & set(store.request_departments(conn, request_id)))


def can_access_item(conn, user, item) -> bool:
    if user["role"] == "apostle":
        return item["queue"] == QUEUE_APOSTOLIC
    return can_access_request(conn, user, item["request_id"])


def deny(conn, user, what, item_id=None, request_id=None, reason="not authorized"):
    audit.log(conn, user["username"], "access_denied", item_id=item_id,
              request_id=request_id, detail=f"{what}: {reason}")
    raise AccessDenied(f"{user['username']} is not authorized ({reason})")


def require_item_access(conn, user, item_id, what="item"):
    item = store.get_item(conn, item_id)
    if item is None:
        raise NotFound(f"item {item_id} not found")
    if not can_access_item(conn, user, item):
        deny(conn, user, what, item_id=item_id, request_id=item["request_id"])
    return item


def require_request_access(conn, user, request_id, what="request"):
    if store.get_request(conn, request_id) is None:
        raise NotFound(f"request {request_id} not found")
    if not can_access_request(conn, user, request_id):
        deny(conn, user, what, request_id=request_id)


def visible_items(conn, user, request_id):
    """Items of a request the user may see (apostle sees only the apostolic queue)."""
    require_request_access(conn, user, request_id)
    items = store.items_of_request(conn, request_id)
    if user["role"] == "apostle":
        items = [i for i in items if i["queue"] == QUEUE_APOSTOLIC]
    return items


def visible_requests(conn, user):
    return [r for r in store.all_requests(conn) if can_access_request(conn, user, r["id"])]
