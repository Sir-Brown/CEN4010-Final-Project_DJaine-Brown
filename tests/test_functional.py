"""FR-1 .. FR-9: one or more tests per functional requirement."""
import pytest

from app import audit, deadline, intake, review, store, tasks
from app.errors import AccessDenied, AuthorityViolation, StaleState, ValidationError


# FR-1: every item carries source, date received, department(s), and request
def test_fr1_item_traceable_to_source(conn, data):
    item = store.get_item(conn, data["retreat_venue"])
    assert item["source_channel"] == "email"
    assert item["source_timestamp"] and item["request_id"]
    assert store.request_departments(conn, item["request_id"])


def test_fr1_intake_rejects_missing_source(conn, U):
    payload = {"request_title": "R", "departments": ["Children & Youth Ministry"], "title": "x"}
    with pytest.raises(ValidationError):
        intake.submit_request(conn, U("staff.youth"), payload, {"channel": "email"})
    with pytest.raises(ValidationError):
        intake.submit_request(conn, U("staff.youth"), payload, {"timestamp": "2026-12-01T09:00:00"})
    with pytest.raises(ValidationError):
        intake.submit_request(conn, U("staff.youth"), payload, None)
    assert conn.execute("SELECT COUNT(*) FROM items").fetchone()[0] == 0


# FR-2: outstanding items, owning department, and due dates visible together
def test_fr2_request_lists_items_owner_dept_due(conn, data, U):
    from app import access
    rid = store.get_item(conn, data["retreat_venue"])["request_id"]
    items = access.visible_items(conn, U("head.youth"), rid)
    assert len(items) >= 3
    assert all(i["owner_department"] and "due_date" in i.keys() for i in items)


# FR-3: three distinct, labeled states
def test_fr3_distinct_states(conn, data, U):
    venue, budget = data["retreat_venue"], data["retreat_budget"]
    review.submit_review(conn, U("head.facilities"), venue, "validate",
                         store.get_item(conn, venue)["version"])
    states = {store.get_item(conn, venue)["status"],        # verified
              store.get_item(conn, budget)["status"],       # conflicting
              store.get_item(conn, data["van_report"])["status"]}  # unverified
    assert states == {"verified", "conflicting", "unverified"}


# FR-4: a conflicting update is flagged in the same session, never overwritten
def test_fr4_conflict_flagged_not_overwritten(conn, data, U, SRC):
    b = data["retreat_budget"]  # seeded: 1800 on file, 2400 incoming
    item = store.get_item(conn, b)
    assert item["status"] == "conflicting" and item["field_value"] == "1800"
    conf = store.conflicts_of(conn, b)
    assert conf[0]["existing_value"] == "1800" and conf[0]["incoming_value"] == "2400"
    assert any(c["value"] == "conflict" for c in store.candidates_of(conn, b))


def test_fr4_matching_update_is_not_a_conflict(conn, data, U, SRC):
    b = data["retreat_budget"]  # 1800 on file
    assert intake.submit_update(conn, U("staff.finance"), b, "field_value", "1800", SRC()) == "confirmed"
    n = conn.execute("SELECT COUNT(*) FROM conflicts WHERE item_id = ?", (b,)).fetchone()[0]
    assert n == 1  # only the seeded conflict; the matching update added none


# FR-5: correction keeps prior value, new value, user, timestamp
def test_fr5_correction_history(conn, data, U):
    b = data["retreat_budget"]
    review.submit_review(conn, U("head.finance"), b, "correct",
                         store.get_item(conn, b)["version"], new_value="2400")
    row = [h for h in audit.history(conn, b) if h["action"] == "review:correct_value"][0]
    assert (row["prior"], row["new"], row["actor"]) == ("1800", "2400", "head.finance")
    assert row["ts"].startswith("2026-12-01")
    assert store.get_item(conn, b)["status"] == "verified"


def test_fr5_validate_blocked_while_conflicting(conn, data, U):
    b = data["retreat_budget"]
    with pytest.raises(ValidationError):
        review.submit_review(conn, U("head.finance"), b, "validate",
                             store.get_item(conn, b)["version"])


# FR-6: Apostolic items stay in the Apostolic queue and cannot be decided elsewhere
def test_fr6_sensitive_item_routed_and_not_resolved_by_others(conn, data, U):
    p = data["policy"]
    item = store.get_item(conn, p)
    assert item["queue"] == "apostolic" and item["status"] == "pending_apostolic_review"
    for who in ("head.youth", "head.pastoral", "church.admin"):
        for action in ("validate", "resolve", "reject"):
            with pytest.raises(AccessDenied):
                review.submit_review(conn, U(who), p, action, item["version"], note="x")
    assert store.get_item(conn, p)["status"] == "pending_apostolic_review"


def test_fr6_only_apostle_can_resolve_and_it_is_recorded(conn, data, U):
    p = data["policy"]
    v = store.get_item(conn, p)["version"]
    assert review.submit_review(conn, U("apostle.sam"), p, "resolve", v, note="Decided in person") == "resolved"
    assert [h["actor"] for h in audit.history(conn, p) if h["action"] == "outcome"] == ["apostle.sam"]


def test_fr6_dept_head_escalation_goes_to_apostolic_queue(conn, data, U):
    a = data["retreat_venue"]
    v = store.get_item(conn, a)["version"]
    with pytest.raises(ValidationError):  # reason required
        review.submit_review(conn, U("head.facilities"), a, "escalate", v)
    review.submit_review(conn, U("head.facilities"), a, "escalate", v, note="Needs church-wide call")
    item = store.get_item(conn, a)
    assert item["queue"] == "apostolic" and item["status"] == "pending_apostolic_review"


# FR-7: overdue indicator shows, independent of the notification service
def test_fr7_overdue_flag_set(conn, data):
    flagged = deadline.scan(conn)
    assert data["van_report"] in flagged or store.get_item(conn, data["van_report"])["overdue"] == 1
    assert store.get_item(conn, data["van_report"])["overdue"] == 1
    assert store.get_item(conn, data["retreat_venue"])["overdue"] == 0


def test_fr7_overdue_visible_when_notifications_down(conn, data, notifier):
    notifier.available = False
    conn.execute("UPDATE items SET overdue = 0")
    deadline.scan(conn, notifier)
    assert store.get_item(conn, data["van_report"])["overdue"] == 1
    assert any(h["action"] == "notification_failed" for h in audit.history(conn, data["van_report"]))


def test_fr7_monitor_never_changes_status_or_owner(conn, data):
    before = store.get_item(conn, data["van_report"])
    conn.execute("UPDATE items SET overdue = 0")
    deadline.scan(conn)
    after = store.get_item(conn, data["van_report"])
    assert (before["status"], before["owner"]) == (after["status"], after["owner"])


# FR-8: unauthorized access is denied and logged (see also test_quality.py NFR-1)
def test_fr8_cross_department_denied_and_logged(conn, data, U):
    with pytest.raises(AccessDenied):
        review.submit_review(conn, U("head.missions"), data["retreat_venue"], "validate", 1)
    row = conn.execute("SELECT * FROM audit WHERE action='access_denied'").fetchone()
    assert row["actor"] == "head.missions" and row["item_id"] == data["retreat_venue"]


# FR-9: full history reconstructable
def test_fr9_history_reconstructs_status(conn, data, U, SRC):
    a = data["retreat_venue"]
    intake.submit_update(conn, U("staff.youth"), a, "due_date", "2026-12-20", SRC("phone"))  # conflict
    review.submit_review(conn, U("head.facilities"), a, "correct",
                         store.get_item(conn, a)["version"], new_value="2026-12-20")
    review.submit_review(conn, U("head.facilities"), a, "resolve",
                         store.get_item(conn, a)["version"])
    actions = [h["action"] for h in audit.history(conn, a)]
    for expected in ("intake", "conflict_detected", "review:correct", "review:resolve", "outcome"):
        assert expected in actions
    assert actions.index("intake") < actions.index("conflict_detected") < actions.index("outcome")


# Task & Queue
def test_assignment_requires_human_and_valid_owner(conn, data, U):
    a = data["retreat_venue"]
    tasks.assign_task(conn, U("head.facilities"), a, owner="staff.facilities", due_date="2026-12-09")
    item = store.get_item(conn, a)
    assert (item["owner"], item["due_date"]) == ("staff.facilities", "2026-12-09")
    with pytest.raises(AccessDenied):
        tasks.assign_task(conn, U("staff.youth"), a, owner="staff.youth")
    with pytest.raises(ValidationError):
        tasks.assign_task(conn, U("head.facilities"), a, owner="staff.missions")
