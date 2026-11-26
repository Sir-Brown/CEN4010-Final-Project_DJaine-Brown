"""Synthetic demo data. Nothing here is real: names, departments' people, and
requests are invented for the course. Run: python -m app.seed
"""
import os
from datetime import timedelta

from werkzeug.security import generate_password_hash

from . import clock, db, intake, orchestrator, store
from .constants import DEPARTMENTS

M, Y, F, FIN, C, P = DEPARTMENTS

USERS = [
    # username, display name, role, departments
    ("church.admin", "Pat (Church Administrator)", "admin", []),
    ("apostle.sam", "Sam (Apostle)", "apostle", []),
    ("head.missions", "Morgan (Missions head)", "dept_head", [M]),
    ("head.youth", "Yael (Youth head)", "dept_head", [Y]),
    ("head.facilities", "Frankie (Facilities head)", "dept_head", [F]),
    ("head.finance", "Fin (Finance head)", "dept_head", [FIN]),
    ("head.comms", "Cory (Communications head)", "dept_head", [C]),
    ("head.pastoral", "Pia (Pastoral Care head)", "dept_head", [P]),
    ("staff.youth", "Yuri (Youth staff)", "staff", [Y]),
    ("staff.facilities", "Fay (Facilities staff)", "staff", [F]),
    ("staff.finance", "Fox (Finance staff)", "staff", [FIN]),
    ("staff.missions", "Mia (Missions staff)", "staff", [M]),
]


def seed_users(conn, password):
    pw = generate_password_hash(password)
    for username, name, role, depts in USERS:
        cur = conn.execute(
            "INSERT OR IGNORE INTO users (username, display_name, role, password_hash)"
            " VALUES (?,?,?,?)", (username, name, role, pw))
        uid = cur.lastrowid or store.get_user(conn, username)["id"]
        for d in depts:
            conn.execute("INSERT OR IGNORE INTO user_departments VALUES (?,?)", (uid, d))
    conn.commit()


def seed_sample_data(conn):
    """A few synthetic requests covering normal and exception cases."""
    today = clock.today()
    now = clock.now().replace(microsecond=0).isoformat()
    youth, fac, fin = (store.get_user(conn, u) for u in ("staff.youth", "staff.facilities", "staff.finance"))
    admin = store.get_user(conn, "church.admin")
    missions = store.get_user(conn, "staff.missions")

    def src(channel, ref=""):
        return {"channel": channel, "timestamp": now, "reference": ref}

    # REQ 1: youth retreat across Youth, Facilities, Finance (normal + conflict + overdue)
    a = intake.submit_request(conn, youth, {
        "request_title": "Youth Summer Retreat",
        "departments": [Y, F, FIN], "title": "Confirm retreat venue and room availability",
        "description": "Youth needs the fellowship room for Aug 14; confirm the venue.",
        "owner_department": F, "category": "scheduling",
        "due_date": (today + timedelta(days=5)).isoformat()},
        src("email", "Thread: Retreat venue"))
    rid = store.get_item(conn, a)["request_id"]
    b = intake.submit_request(conn, youth, {
        "request_id": rid, "title": "Retreat budget estimate",
        "description": "Finance needs an itemized budget for the retreat.",
        "owner_department": FIN, "category": "budget", "field_name": "amount",
        "field_value": "1800", "due_date": (today + timedelta(days=9)).isoformat()},
        src("spreadsheet", "Retreat budget v1"))
    intake.submit_update(conn, fin, b, "field_value", "2400", src("email", "Finance reply"))
    c = intake.submit_request(conn, fac, {
        "request_id": rid, "title": "Send van maintenance report to Youth",
        "owner_department": F, "category": "information_request",
        "due_date": (today - timedelta(days=3)).isoformat()},
        src("phone", "Call with Facilities"))

    # REQ 2: missions outreach event (budget above approval threshold)
    d = intake.submit_request(conn, missions, {
        "request_title": "Community Outreach Event",
        "departments": [M, FIN], "title": "Approve outreach event budget",
        "description": "Large outreach event; the budget needs sign-off.",
        "owner_department": FIN, "category": "budget",
        "field_name": "amount", "field_value": "7500",
        "due_date": (today + timedelta(days=12)).isoformat()},
        src("form", "Outreach request form"))

    # REQ 3: whole-church policy question (held for the Apostle by rule)
    e = intake.submit_request(conn, admin, {
        "request_title": "Volunteer Conduct Policy",
        "departments": [Y, P], "title": "Review volunteer conduct policy wording",
        "description": "Policy applies to all members who serve.",
        "owner_department": P, "category": "whole_church"},
        src("meeting", "Leadership meeting notes"))

    for item_id in (a, b, c, d, e):
        orchestrator.propose_candidates(conn, item_id)
    return {"retreat_venue": a, "retreat_budget": b, "van_report": c,
            "outreach_budget": d, "policy": e}


def main():
    path = os.environ.get("TRACKER_DB", "tracker.db")
    password = os.environ.get("DEMO_PASSWORD", "demo-pass")
    if os.path.exists(path):
        os.remove(path)
    conn = db.connect(path)
    db.init_db(conn)
    seed_users(conn, password)
    ids = seed_sample_data(conn)
    from . import deadline
    deadline.scan(conn)
    print(f"Seeded {path} with synthetic data. Demo password: {password}")
    print("Users:", ", ".join(u[0] for u in USERS))
    print("Item ids:", ids)


if __name__ == "__main__":
    main()
