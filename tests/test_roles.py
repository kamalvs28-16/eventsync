from app.services.checkin_service import issue_code, check_in


def login(client, user, pw="pw"):
    return client.post("/login", data={"username": user, "password": pw})


def test_participant_forbidden_on_staff_routes(app, world):
    c = app.test_client()
    login(c, "p1")
    assert c.get("/kiosk").status_code == 403
    assert c.get("/audit").status_code == 403
    assert c.get("/organizer").status_code == 403
    assert c.post(f"/registrations/{world['r1'].id}/revoke").status_code == 403


def test_checker_forbidden_on_organizer_routes(app, world):
    c = app.test_client()
    login(c, "chk")
    assert c.get("/audit").status_code == 403
    assert c.post(f"/registrations/{world['r1'].id}/revoke").status_code == 403


def test_organizer_revoke_blocks_checkin(app, world):
    raw = issue_code(world["r1"])
    rid, sid = world["r1"].id, world["s1"].id
    c = app.test_client()
    login(c, "org")
    assert c.post(f"/registrations/{rid}/revoke").status_code == 302
    assert check_in(raw, sid, "k", None).reason == "revoked"