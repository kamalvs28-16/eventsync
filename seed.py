import os
from datetime import timedelta
from dotenv import load_dotenv

load_dotenv()

from app import create_app
from app.extensions import db
from app.models import User, Event, WorkshopSession, utcnow

app = create_app()

with app.app_context():
    pw = os.environ.get("SEED_PASSWORD")
    if not pw:
        raise SystemExit("SEED_PASSWORD is missing in .env")

    users = [("organizer1", "organizer"), ("checker1", "checker"), ("checker2", "checker")]
    users += [(f"participant{i}", "participant") for i in range(1, 9)]
    for name, role in users:
        if not User.query.filter_by(username=name).first():
            u = User(username=name, role=role)
            u.set_password(pw)
            db.session.add(u)
    db.session.commit()

    if not Event.query.first():
        org = User.query.filter_by(username="organizer1").one()
        ev = Event(name="Flask Workshop Day", created_by=org.id)
        db.session.add(ev)
        db.session.flush()
        for title, cap in [("Intro to Flask", 5), ("Databases 101", 3), ("Realtime Apps", 2)]:
            db.session.add(WorkshopSession(event_id=ev.id, title=title,
                                           starts_at=utcnow() + timedelta(hours=1),
                                           capacity=cap))
        db.session.commit()
    print("Seeded: 11 users, 1 event, 3 sessions.")