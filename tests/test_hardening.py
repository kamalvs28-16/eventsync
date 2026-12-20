from app import create_app
from app.extensions import db


def test_security_headers_present(app, world):
    r = app.test_client().get("/login")
    assert r.headers["X-Content-Type-Options"] == "nosniff"
    assert r.headers["X-Frame-Options"] == "DENY"
    assert "default-src" in r.headers["Content-Security-Policy"]


def test_404_page_does_not_leak_details(app, world):
    r = app.test_client().get("/does-not-exist")
    assert r.status_code == 404
    assert b"Traceback" not in r.data


def test_csrf_blocks_post_without_token(tmp_path):
    # Separate app with CSRF left ON (the shared test app turns it off)
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "csrf-test-key",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'csrf.db'}",
    })
    with app.app_context():
        db.create_all()
    r = app.test_client().post("/login", data={"username": "x", "password": "y"})
    assert r.status_code == 400