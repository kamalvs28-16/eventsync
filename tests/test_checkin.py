import threading
from datetime import timedelta
from app.extensions import db
from app.models import Checkin, CheckinCode, utcnow
from app.services.checkin_service import issue_code, check_in


def test_happy_path_and_double_scan(world):
    raw = issue_code(world["r1"])
    a = check_in(raw, world["s1"].id, "k1", None)
    b = check_in(raw, world["s1"].id, "k2", None)
    assert (a.status, b.status) == ("checked_in", "already_checked_in")
    assert Checkin.query.count() == 1


def test_expired_code_rejected(world):
    raw = issue_code(world["r1"])
    CheckinCode.query.update({"expires_at": utcnow() - timedelta(seconds=20)})
    db.session.commit()
    assert check_in(raw, world["s1"].id, "k1", None).reason == "expired"


def test_repeat_after_expiry_is_idempotent(world):
    """The mentor's hidden challenge: duplicate scan, code expired 20 seconds ago."""
    raw = issue_code(world["r1"])
    check_in(raw, world["s1"].id, "k1", None)
    CheckinCode.query.update({"expires_at": utcnow() - timedelta(seconds=20)})
    db.session.commit()
    r = check_in(raw, world["s1"].id, "k2", None)
    assert r.status == "already_checked_in"
    assert Checkin.query.count() == 1


def test_wrong_session_invalid_and_revoked(world):
    raw = issue_code(world["r1"])
    assert check_in(raw, world["s2"].id, "k", None).reason == "wrong_session"
    assert check_in("nonsense", world["s1"].id, "k", None).reason == "invalid_code"
    CheckinCode.query.update({"status": "revoked"})
    db.session.commit()
    assert check_in(raw, world["s1"].id, "k", None).reason == "revoked"


def test_capacity_full(world):
    c1, c2 = issue_code(world["r1"]), issue_code(world["r2"])
    assert check_in(c1, world["s1"].id, "k", None).status == "checked_in"
    assert check_in(c2, world["s1"].id, "k", None).reason == "session_full"


def _race(app, calls):
    """Run all check_in calls at the same moment, each in its own thread and DB session."""
    barrier = threading.Barrier(len(calls))
    results = []

    def worker(args):
        with app.app_context():
            barrier.wait()
            results.append(check_in(*args))

    threads = [threading.Thread(target=worker, args=(c,)) for c in calls]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    return results


def test_two_kiosks_same_code_one_count(app, world):
    raw = issue_code(world["r1"])
    res = _race(app, [(raw, world["s1"].id, "k1", None),
                      (raw, world["s1"].id, "k2", None)])
    assert sorted(r.status for r in res) == ["already_checked_in", "checked_in"]
    assert Checkin.query.count() == 1


def test_last_seat_race_two_people(app, world):
    c1, c2 = issue_code(world["r1"]), issue_code(world["r2"])
    res = _race(app, [(c1, world["s1"].id, "k1", None),
                      (c2, world["s1"].id, "k2", None)])
    assert sorted(r.status for r in res) == ["checked_in", "rejected"]
    assert Checkin.query.count() == 1