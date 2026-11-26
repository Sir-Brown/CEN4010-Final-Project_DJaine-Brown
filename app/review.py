"""Review Workbench: the only module that can validate, correct, reject,
resolve, or escalate an item (FR-5, FR-6, NFR-8, NFR-9).

It registers the status-writer token with the State Store at import time.
No other module imports ``_TOKEN``; ``tests/test_authority.py`` checks that
structurally.
"""
from . import access, audit, store
from .constants import (CORRECTABLE_FIELDS, QUEUE_APOSTOLIC, REVIEW_ROLES,
                        SENSITIVE_CATEGORIES)
from .errors import StaleState, ValidationError

_TOKEN = object()
store.register_status_writer(_TOKEN)

ACTIONS = ("validate", "correct", "reject", "resolve", "escalate")


def submit_review(conn, actor, item_id, action, expected_version,
                  new_value=None, field=None, note=""):
    """Apply one human review action. Returns the item's new status."""
    item = access.require_item_access(conn, actor, item_id, what="review")
    rid, who = item["request_id"], actor["username"]

    if action not in ACTIONS:
        raise ValidationError(f"action must be one of {', '.join(ACTIONS)}")
    if actor["role"] not in REVIEW_ROLES:
        access.deny(conn, actor, "review", item_id=item_id, request_id=rid,
                    reason="role cannot review")

    # Authority boundary: Apostolic items can only be acted on by the Apostle.
    apostolic = item["queue"] == QUEUE_APOSTOLIC or item["category"] in SENSITIVE_CATEGORIES
    if apostolic and actor["role"] != "apostle":
        access.deny(conn, actor, "review", item_id=item_id, request_id=rid,
                    reason="item requires Apostolic review")

    if item["version"] != int(expected_version):
        audit.log(conn, who, "stale_rejected", item_id=item_id, request_id=rid,
                  detail=f"expected v{expected_version}, current v{item['version']}")
        raise StaleState("this item changed since you opened it; reload and review again")

    prior = item["status"]
    note = (note or "").strip()

    if action == "escalate":
        if apostolic:
            raise ValidationError("item is already in the Apostolic queue")
        if not note:
            raise ValidationError("a reason is required to escalate")
        conn.execute("UPDATE items SET queue = ? WHERE id = ?", (QUEUE_APOSTOLIC, item_id))
        store.set_status(conn, item_id, "pending_apostolic_review", _TOKEN)
        new = "pending_apostolic_review"

    elif action == "validate":
        if prior == "conflicting":
            raise ValidationError("conflicting item: choose a value with 'correct' first")
        if not item["source_channel"] or not item["source_timestamp"]:
            raise ValidationError("an item without a traceable source cannot be verified")
        store.set_status(conn, item_id, "verified", _TOKEN)
        new = "verified"

    elif action == "correct":
        open_conflict = conn.execute(
            "SELECT * FROM conflicts WHERE item_id = ? AND status = 'open' ORDER BY id DESC",
            (item_id,)).fetchone()
        field = field or (open_conflict["field"] if open_conflict else "field_value")
        if field not in CORRECTABLE_FIELDS:
            raise ValidationError(f"field must be one of {', '.join(CORRECTABLE_FIELDS)}")
        if not (new_value or "").strip():
            raise ValidationError("a corrected value is required")
        old_value = item[field]
        store.update_fields(conn, item_id, **{field: new_value.strip()})
        conn.execute("UPDATE conflicts SET status = 'resolved_by_correction' WHERE item_id = ?"
                     " AND status = 'open'", (item_id,))
        store.set_status(conn, item_id, "verified", _TOKEN)
        new = "verified"
        audit.log(conn, who, "review:correct_value", item_id=item_id, request_id=rid,
                  prior=old_value, new=new_value.strip(), detail=f"field={field}", commit=False)

    elif action == "reject":
        if not note:
            raise ValidationError("a reason is required to reject")
        store.set_status(conn, item_id, "resolved", _TOKEN)
        new = "resolved"

    else:  # resolve
        if prior == "conflicting":
            raise ValidationError("conflicting item cannot be resolved until corrected")
        if prior not in ("verified", "pending_apostolic_review"):
            raise ValidationError("only a verified item (or one pending Apostolic review) can be resolved")
        store.set_status(conn, item_id, "resolved", _TOKEN)
        new = "resolved"

    if new == "resolved":
        store.set_overdue_flag(conn, item_id, False)
    audit.log(conn, who, f"review:{action}", item_id=item_id, request_id=rid,
              prior=prior, new=new, detail=note or None, commit=False)
    if new == "resolved":
        audit.log(conn, who, "outcome", item_id=item_id, request_id=rid,
                  new="rejected" if action == "reject" else "resolved",
                  detail=note or None, commit=False)
    conn.commit()
    return new
