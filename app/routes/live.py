import json
import time
from flask import Blueprint, Response, jsonify, render_template, request, stream_with_context
from sqlalchemy import func
from ..auth import role_required
from ..extensions import db
from ..models import WorkshopSession, Checkin, User, utcnow

bp = Blueprint("live", __name__)


def summary_payload():
    """Per-session counts, taken straight from the unique rows in the checkins table."""
    rows = (db.session.query(WorkshopSession.id, WorkshopSession.title,
                             WorkshopSession.capacity, func.count(Checkin.id))
            .outerjoin(Checkin, Checkin.session_id == WorkshopSession.id)
            .group_by(WorkshopSession.id)
            .order_by(WorkshopSession.starts_at, WorkshopSession.id).all())
    sessions = [{"id": r[0], "title": r[1], "capacity": r[2],
                 "checked_in": r[3], "remaining": max(r[2] - r[3], 0),
                 "full": r[3] >= r[2]} for r in rows]
    return {"generated_at_ms": int(time.time() * 1000),
            "total_checked_in": sum(s["checked_in"] for s in sessions),
            "sessions": sessions}


@bp.get("/dashboard")
@role_required("checker", "organizer")
def dashboard():
    return render_template("dashboard.html")


@bp.get("/api/summary")
@role_required("checker", "organizer")
def summary():
    return jsonify(summary_payload())


@bp.get("/stream")
@role_required("checker", "organizer")
def stream():
    def gen():
        while True:
            yield f"data: {json.dumps(summary_payload())}\n\n"
            db.session.remove()          # release the DB connection each loop
            time.sleep(2)

    return Response(stream_with_context(gen()), mimetype="text/event-stream",
                    headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@bp.get("/api/checkins")
@role_required("checker", "organizer")
def checkins():
    q = db.session.query(Checkin, User.username).join(User, User.id == Checkin.user_id)
    sid = request.args.get("session_id", type=int)
    if sid:
        q = q.filter(Checkin.session_id == sid)
    term = request.args.get("q", "").strip()[:40]
    if term:
        q = q.filter(User.username.ilike(f"%{term}%"))
    rows = q.order_by(Checkin.checked_in_at.desc(), Checkin.id.desc()).limit(50).all()
    return jsonify([{"user": u, "kiosk": c.kiosk_id, "session_id": c.session_id,
                     "time_ms": int(c.checked_in_at.timestamp() * 1000)
                     if False else c.checked_in_at.isoformat() + "Z"}
                    for c, u in rows])