import pytest
from app import create_app
from app.extensions import db
from app.models import User, Event, WorkshopSession, Registration, utcnow


@pytest.fixture
def app(tmp_path):
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-key",
        "WTF_CSRF_ENABLED": False,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 't.db'}",
        "CODE_TTL_SECONDS": 180,
    })
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()


def make_user(name, role):
    u = User(username=name, role=role)
    u.set_password("pw")
    db.session.add(u)
    db.session.flush()
    return u


@pytest.fixture
def world(app):
    """1 organizer, 1 checker, 2 participants, session S1 (capacity 1), session S2 (capacity 5)."""
    org = make_user("org", "organizer")
    chk = make_user("chk", "checker")
    p1 = make_user("p1", "participant")
    p2 = make_user("p2", "participant")
    ev = Event(name="E", created_by=org.id)
    db.session.add(ev)
    db.session.flush()
    s1 = WorkshopSession(event_id=ev.id, title="S1", starts_at=utcnow(), capacity=1)
    s2 = WorkshopSession(event_id=ev.id, title="S2", starts_at=utcnow(), capacity=5)
    db.session.add_all([s1, s2])
    db.session.flush()
    r1 = Registration(session_id=s1.id, user_id=p1.id)
    r2 = Registration(session_id=s1.id, user_id=p2.id)
    db.session.add_all([r1, r2])
    db.session.commit()
    return dict(org=org, chk=chk, s1=s1, s2=s2, r1=r1, r2=r2)