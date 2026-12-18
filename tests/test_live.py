from app.models import Checkin
from app.services.checkin_service import issue_code, check_in
from app.routes.live import summary_payload


def login(client, user, pw="pw"):
    return client.post("/login", data={"username": user, "password": pw})


def test_totals_reconcile_with_unique_checkins(app, world):
    c1, c2 = issue_code(world["r1"]), issue_code(world["r2"])
    sid = world["s1"].id
    check_in(c1, sid, "k1", None)
    check_in(c1, sid, "k2", None)       # duplicate scan, must not add a count
    check_in(c2, sid, "k1", None)       # session full (capacity 1)
    data = summary_payload()
    assert data["total_checked_in"] == Checkin.query.count() == 1
    s1 = next(s for s in data["sessions"] if s["id"] == sid)
    assert s1["checked_in"] == 1 and s1["remaining"] == 0 and s1["full"] is True


def test_participant_blocked_from_live_endpoints(app, world):
    c = app.test_client()
    login(c, "p1")
    for url in ("/dashboard", "/api/summary", "/api/checkins", "/stream"):
        assert c.get(url).status_code == 403


def test_anonymous_blocked_from_live_endpoints(app, world):
    c = app.test_client()
    for url in ("/dashboard", "/api/summary", "/stream"):
        assert c.get(url).status_code == 302


def test_checker_can_read_summary(app, world):
    c = app.test_client()
    login(c, "chk")
    r = c.get("/api/summary")
    assert r.status_code == 200
    assert "sessions" in r.get_json()