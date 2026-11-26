"""Web interface: thin layer over the services. Contains no business rules."""
import hmac
import secrets
from functools import wraps

from flask import (Blueprint, abort, current_app, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash

from . import access, audit, deadline, intake, orchestrator, review, store, tasks
from .constants import (CATEGORIES, CHANNELS, DEPARTMENTS, QUEUE_APOSTOLIC, STATUS_LABELS)
from .errors import (AccessDenied, NotFound, StaleState, TrackerError, ValidationError)

bp = Blueprint("main", __name__)


def conn():
    return current_app.get_conn()


@bp.before_app_request
def load_user():
    g.user = None
    if "username" in session:
        g.user = store.get_user(conn(), session["username"])
    if request.method == "POST":
        sent = request.form.get("csrf_token", "")
        expected = session.get("csrf", "")
        if not expected or not hmac.compare_digest(sent, expected):
            abort(400, "invalid form token")


@bp.app_context_processor
def inject():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"csrf_token": session["csrf"], "user": g.get("user"), "STATUS_LABELS": STATUS_LABELS}


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if g.user is None:
            return redirect(url_for("main.login"))
        return fn(*a, **kw)
    return wrapper


@bp.errorhandler(AccessDenied)
def denied(e):
    return render_template("error.html", title="Access denied", message=str(e)), 403


@bp.errorhandler(NotFound)
def notfound(e):
    return render_template("error.html", title="Not found", message=str(e)), 404


@bp.errorhandler(StaleState)
def stale(e):
    return render_template("error.html", title="Item changed", message=str(e)), 409


@bp.errorhandler(ValidationError)
def invalid(e):
    return render_template("error.html", title="Please fix this", message=str(e)), 400


# ---- auth ------------------------------------------------------------------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = store.get_user(conn(), request.form.get("username", "").strip())
        if u and check_password_hash(u["password_hash"], request.form.get("password", "")):
            session.clear()
            session["username"] = u["username"]
            return redirect(url_for("main.dashboard"))
        audit.log(conn(), request.form.get("username", "?")[:60], "login_failed")
        flash("Wrong username or password.")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("main.login"))


# ---- pages -----------------------------------------------------------------
@bp.route("/")
@login_required
def dashboard():
    deadline.scan(conn(), current_app.notifier)
    rows = []
    for r in access.visible_requests(conn(), g.user):
        items = access.visible_items(conn(), g.user, r["id"])
        rows.append({
            "request": r,
            "departments": store.request_departments(conn(), r["id"]),
            "open": sum(1 for i in items if i["status"] != "resolved"),
            "overdue": sum(1 for i in items if i["overdue"]),
            "conflicts": sum(1 for i in items if i["status"] == "conflicting"),
        })
    return render_template("dashboard.html", rows=rows)


@bp.route("/requests/<int:rid>")
@login_required
def request_view(rid):
    items = access.visible_items(conn(), g.user, rid)
    return render_template("request.html", req=store.get_request(conn(), rid),
                           departments=store.request_departments(conn(), rid), items=items)


@bp.route("/items/<int:item_id>")
@login_required
def item_view(item_id):
    item = access.require_item_access(conn(), g.user, item_id)
    return render_template(
        "item.html", item=item, candidates=store.candidates_of(conn(), item_id),
        conflicts=store.conflicts_of(conn(), item_id), history=audit.history(conn(), item_id),
        departments=store.request_departments(conn(), item["request_id"]), channels=CHANNELS)


@bp.route("/apostolic")
@login_required
def apostolic_queue():
    if g.user["role"] not in ("apostle", "admin"):
        access.deny(conn(), g.user, "apostolic queue", reason="role cannot view the queue")
    items = conn().execute(
        "SELECT * FROM items WHERE queue = ? ORDER BY status = 'resolved', id",
        (QUEUE_APOSTOLIC,)).fetchall()
    return render_template("queue.html", items=items)


@bp.route("/audit")
@login_required
def audit_view():
    if g.user["role"] != "admin":
        access.deny(conn(), g.user, "audit log", reason="administrator only")
    return render_template("audit.html", entries=audit.all_entries(conn()))


@bp.route("/submit", methods=["GET", "POST"])
@login_required
def submit():
    if request.method == "POST":
        f = request.form
        payload = {
            "request_id": f.get("request_id") or None,
            "request_title": f.get("request_title"),
            "departments": f.getlist("departments"),
            "title": f.get("title"), "description": f.get("description"),
            "category": f.get("category") or "routine",
            "owner_department": f.get("owner_department") or None,
            "due_date": f.get("due_date"),
            "field_name": f.get("field_name"), "field_value": f.get("field_value"),
        }
        source = {"channel": f.get("channel"), "timestamp": f.get("timestamp"),
                  "reference": f.get("reference")}
        item_id = intake.submit_request(conn(), g.user, payload, source)
        orchestrator.propose_candidates(conn(), item_id)
        flash("Item registered. Suggestions below are candidates until a person reviews them.")
        return redirect(url_for("main.item_view", item_id=item_id))
    return render_template("submit.html", requests=access.visible_requests(conn(), g.user),
                           departments=DEPARTMENTS, categories=CATEGORIES, channels=CHANNELS)


@bp.route("/items/<int:item_id>/update", methods=["POST"])
@login_required
def item_update(item_id):
    f = request.form
    result = intake.submit_update(conn(), g.user, item_id, f.get("field"), f.get("value"),
                                  {"channel": f.get("channel"), "timestamp": f.get("timestamp"),
                                   "reference": f.get("reference")})
    orchestrator.propose_candidates(conn(), item_id)
    flash({"added": "Information added.", "confirmed": "Matches what is on file.",
           "conflict": "This conflicts with what is on file. The item is held for review."}[result])
    return redirect(url_for("main.item_view", item_id=item_id))


@bp.route("/items/<int:item_id>/assign", methods=["POST"])
@login_required
def item_assign(item_id):
    f = request.form
    tasks.assign_task(conn(), g.user, item_id, owner=f.get("owner") or None,
                      due_date=f.get("due_date") or None,
                      accept_candidate_ids=[int(x) for x in f.getlist("accept")])
    flash("Assignment saved.")
    return redirect(url_for("main.item_view", item_id=item_id))


@bp.route("/items/<int:item_id>/review", methods=["POST"])
@login_required
def item_review(item_id):
    f = request.form
    new = review.submit_review(conn(), g.user, item_id, f.get("action"),
                               f.get("expected_version", "0"), new_value=f.get("new_value"),
                               field=f.get("field") or None, note=f.get("note"))
    flash(f"Recorded. Status is now: {STATUS_LABELS[new]}.")
    return redirect(url_for("main.item_view", item_id=item_id))
