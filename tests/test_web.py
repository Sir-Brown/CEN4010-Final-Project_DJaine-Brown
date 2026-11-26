"""End-to-end through the web interface, including NFR-2/5/6."""
import time


def login(client, username, password="test-pass"):
    client.get("/login")
    with client.session_transaction() as s:
        token = s["csrf"]
    r = client.post("/login", data={"username": username, "password": password, "csrf_token": token})
    return r


def token(client):
    client.get("/")
    with client.session_transaction() as s:
        return s["csrf"]


def test_nfr2_login_required_and_bad_password_rejected(app):
    c = app.test_client()
    assert c.get("/").status_code == 302
    r = login(c, "head.youth", "wrong")
    assert r.status_code == 200 and b"Wrong username" in r.data
    assert c.get("/").status_code == 302


def test_nfr2_posts_need_csrf_token(app):
    c = app.test_client()
    login(c, "head.youth")
    assert c.post("/items/1/review", data={"action": "validate"}).status_code == 400


def test_nfr5_items_owner_due_visible_from_landing_in_two_clicks(app):
    c = app.test_client()
    login(c, "head.youth")
    dash = c.get("/")                                   # landing
    assert b"Youth Summer Retreat" in dash.data
    page = c.get("/requests/1")                         # click 1
    assert page.status_code == 200
    for needle in (b"Owning dept", b"Owner", b"Due", b"Confirm retreat venue", b"OVERDUE"):
        assert needle in page.data


def test_nfr6_status_view_loads_under_3_seconds(app):
    c = app.test_client()
    login(c, "head.youth")
    t = time.perf_counter()
    assert c.get("/requests/1").status_code == 200
    assert time.perf_counter() - t < 3


def test_web_unauthorized_view_is_403_and_logged(app):
    c = app.test_client()
    login(c, "head.missions")
    r = c.get("/items/1")
    assert r.status_code == 403 and b"Confirm retreat venue" not in r.data
    with app.app_context():
        n = app.get_conn().execute("SELECT COUNT(*) FROM audit WHERE action='access_denied'").fetchone()[0]
    assert n == 1


def test_web_labels_candidates_and_states(app):
    c = app.test_client()
    login(c, "head.facilities")
    page = c.get("/items/1").data
    assert b"candidate \xe2\x80\x94 not yet reviewed" in page
    assert b"Unverified" in page
    c2 = app.test_client(); login(c2, "head.finance")
    assert b"Conflicting" in c2.get("/items/2").data


def test_web_end_to_end_review_flow(app):
    c = app.test_client()
    login(c, "head.finance")
    t = token(c)
    page = c.get("/items/2").data.decode()
    import re
    version = re.search(r'name="expected_version" value="(\d+)"', page).group(1)
    r = c.post("/items/2/review", data={"csrf_token": t, "action": "correct", "new_value": "2400",
                                        "expected_version": version, "field": ""}, follow_redirects=True)
    assert b"Verified" in r.data and b"review:correct" in r.data
    # stale resubmission is refused with 409
    r2 = c.post("/items/2/review", data={"csrf_token": t, "action": "resolve",
                                         "expected_version": version})
    assert r2.status_code == 409


def test_web_apostolic_queue_visibility(app):
    ap = app.test_client(); login(ap, "apostle.sam")
    q = ap.get("/apostolic").data
    assert b"volunteer conduct policy" in q.lower()
    assert ap.get("/items/1").status_code == 403     # routine item not visible to Apostle
    head = app.test_client(); login(head, "head.youth")
    assert head.get("/apostolic").status_code == 403
