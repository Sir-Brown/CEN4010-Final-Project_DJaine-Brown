"""Request Intake Service (FR-1, FR-4, NFR-3).

Registers a follow-up item or an update from any source channel. A source
channel and timestamp are mandatory: no item can exist without a traceable
source. New information that disagrees with what is on file is never
overwritten; it creates a conflict and a review flag (FR-3, FR-4).
"""
from datetime import datetime

from . import access, audit, clock, store
from .constants import (CATEGORIES, CHANNELS, QUEUE_APOSTOLIC, QUEUE_DEPT_HEAD,
                        SENSITIVE_CATEGORIES)
from .errors import AccessDenied, ValidationError

SUBMIT_ROLES = ("staff", "dept_head", "admin")


def _validate_source(source):
    source = source or {}
    channel = (source.get("channel") or "").strip().lower()
    ts = (source.get("timestamp") or "").strip()
    if channel not in CHANNELS:
        raise ValidationError(f"source channel required, one of: {', '.join(CHANNELS)}")
    if not ts:
        raise ValidationError("source timestamp required")
    try:
        datetime.fromisoformat(ts)
    except ValueError:
        raise ValidationError("source timestamp must be ISO format, e.g. 2026-12-01T09:30:00")
    return {"channel": channel, "timestamp": ts, "reference": (source.get("reference") or "").strip()}


def submit_request(conn, actor, payload, source):
    """Register a new follow-up item. Returns the new item id."""
    src = _validate_source(source)  # no source, no item
    if actor["role"] not in SUBMIT_ROLES:
        access.deny(conn, actor, "intake", reason="role cannot submit")

    title = (payload.get("title") or "").strip()
    if not title:
        raise ValidationError("item title required")
    category = payload.get("category") or "routine"
    if category not in CATEGORIES:
        raise ValidationError(f"unknown category '{category}'")

    request_id = payload.get("request_id")
    if request_id:
        access.require_request_access(conn, actor, int(request_id), what="intake")
        departments = store.request_departments(conn, int(request_id))
    else:
        departments = payload.get("departments") or []
        if not departments or not (payload.get("request_title") or "").strip():
            raise ValidationError("a new request needs a title and at least one department")
        if actor["role"] != "admin":
            mine = store.user_departments(conn, actor["id"])
            if not mine & set(departments):
                access.deny(conn, actor, "intake", reason="not authorized for the departments given")
        request_id = store.create_request(conn, payload["request_title"].strip(), departments)

    owner_dept = payload.get("owner_department") or departments[0]
    sensitive = category in SENSITIVE_CATEGORIES
    now = clock.now().isoformat(timespec="seconds")
    item_id = store.insert_item(
        conn,
        request_id=request_id, title=title,
        description=(payload.get("description") or "").strip(),
        category=category,
        field_name=payload.get("field_name") or None,
        field_value=payload.get("field_value") or None,
        owner_department=owner_dept,
        due_date=payload.get("due_date") or None,
        # Sensitive categories are held for the Apostle by rule. A hold never
        # decides anything; it only keeps the item out of routine resolution (FR-6).
        status="pending_apostolic_review" if sensitive else "unverified",
        queue=QUEUE_APOSTOLIC if sensitive else QUEUE_DEPT_HEAD,
        source_channel=src["channel"], source_reference=src["reference"],
        source_timestamp=src["timestamp"], created_at=now,
    )
    audit.log(conn, actor["username"], "intake", item_id=item_id, request_id=request_id,
              new="pending_apostolic_review" if sensitive else "unverified",
              detail=f"source={src['channel']} @ {src['timestamp']}", commit=False)
    conn.commit()
    return item_id


def submit_update(conn, actor, item_id, field, value, source):
    """New information about an existing item. Conflicts are held, never overwritten."""
    src = _validate_source(source)
    item = access.require_item_access(conn, actor, item_id, what="update")
    if actor["role"] not in SUBMIT_ROLES:
        access.deny(conn, actor, "update", item_id=item_id, request_id=item["request_id"],
                    reason="role cannot submit")
    if field not in ("due_date", "field_value", "description"):
        raise ValidationError("field must be due_date, field_value, or description")
    value = (value or "").strip()
    if not value:
        raise ValidationError("value required")

    existing = item[field]
    detail = f"source={src['channel']} @ {src['timestamp']}"
    if existing in (None, ""):
        store.update_fields(conn, item_id, **{field: value})
        audit.log(conn, actor["username"], "update_added", item_id=item_id,
                  request_id=item["request_id"], prior=existing, new=value,
                  detail=detail, commit=False)
        conn.commit()
        return "added"
    if str(existing) == value:
        audit.log(conn, actor["username"], "update_confirmed", item_id=item_id,
                  request_id=item["request_id"], new=value, detail=detail, commit=False)
        conn.commit()
        return "confirmed"

    # Disagreement: keep both values, hold the item, flag it for review.
    store.add_conflict(conn, item_id, field, existing, value, src["channel"], src["timestamp"])
    store.hold_status(conn, item_id, "conflicting")
    store.add_candidate(conn, item_id, "flag", "conflict",
                        f"{field}: '{existing}' on file vs '{value}' from {src['channel']}",
                        "high", "candidate — not yet reviewed")
    audit.log(conn, actor["username"], "conflict_detected", item_id=item_id,
              request_id=item["request_id"], prior=existing, new=value,
              detail=f"field={field}; {detail}", commit=False)
    conn.commit()
    return "conflict"
