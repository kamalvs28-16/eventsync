from app.models import AuditEntry


def login(client, user, pw="pw"):
    return client.post("/login", data={"username": user, "password": pw})


def test_login_ok_and_bad_password(app, world):
    c = app.test_client()
    assert login(c, "p1", "wrong").status_code == 200      # stays on the login page
    assert login(c, "p1").status_code == 302               # redirected after success


def test_failed_login_is_audited(app, world):
    login(app.test_client(), "p1", "wrong")
    assert AuditEntry.query.filter_by(result="rejected:bad_credentials").count() == 1


def test_anonymous_redirected_to_login(app, world):
    r = app.test_client().get("/")
    assert r.status_code == 302 and "/login" in r.headers["Location"]


def test_logout_requires_post(app, world):
    c = app.test_client()
    login(c, "p1")
    assert c.get("/logout").status_code == 405