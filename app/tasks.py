"""Task & Queue Service: who owns an item and when it is due (FR-2).

Ownership and due dates are set by a person. The orchestrator's suggestions
are shown as candidates and only take effect when a human accepts them here.
"""
from datetime import date

from . import access, audit, store
from .errors import AccessDenied, ValidationError

ASSIGN_ROLES = ("dept_head", "admin")


def assign_task(conn, actor, item_id, owner=None, due_date=None, accept_candidate_ids=()):
    item = access.require_item_access(conn, actor, item_id, what="assign")
    if actor["role"] not in ASSIGN_ROLES:
        access.deny(conn, actor, "assign", item_id=item_id, request_id=item["request_id"],
                    reason="only department heads or the administrator assign work")
    if item["status"] == "resolved":
        raise ValidationError("item is resolved")
    changes = {}
    if owner:
        user = store.get_user(conn, owner)
        if user is None or user["role"] not in ("staff", "dept_head"):
            raise ValidationError("owner must be a department head or staff member")
        if not store.user_departments(conn, user["id"]) & set(
                store.request_departments(conn, item["request_id"])):
            raise ValidationError("owner must belong to a department on this request")
        changes["owner"] = owner
    if due_date:
        try:
            date.fromisoformat(due_date)
        except ValueError:
            raise ValidationError("due date must be YYYY-MM-DD")
        changes["due_date"] = due_date
    if not changes:
        raise ValidationError("nothing to assign")
    store.update_fields(conn, item_id, **changes)
    for cid in accept_candidate_ids:
        conn.execute("UPDATE candidates SET state='accepted' WHERE id=? AND item_id=?",
                     (cid, item_id))
    audit.log(conn, actor["username"], "assign", item_id=item_id, request_id=item["request_id"],
              prior=f"owner={item['owner']}, due={item['due_date']}",
              new=", ".join(f"{k}={v}" for k, v in changes.items()),
              detail="accepted candidates: " + ",".join(map(str, accept_candidate_ids))
              if accept_candidate_ids else None, commit=False)
    conn.commit()
