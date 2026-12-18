from flask import Blueprint, render_template, current_app, flash, redirect, url_for
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from ..extensions import db
from ..auth import role_required
from ..models import WorkshopSession, Registration, Checkin
from ..services.checkin_service import issue_code

bp = Blueprint("participant", __name__)


@bp.get("/sessions")
@role_required("participant")
def sessions():
    rows = WorkshopSession.query.order_by(WorkshopSession.starts_at).all()
    mine = {r.session_id for r in Registration.query.filter_by(user_id=current_user.id)}
    done = {c.session_id for c in Checkin.query.filter_by(user_id=current_user.id)}
    return render_template("sessions.html", sessions=rows, mine=mine, done=done)


@bp.post("/register/<int:session_id>")
@role_required("participant")
def register(session_id):
    ws = db.get_or_404(WorkshopSession, session_id)

    if Checkin.query.filter_by(session_id=ws.id, user_id=current_user.id).first():
        flash("You are already checked in to this session.", "ok")
        return redirect(url_for("participant.sessions"))

    reg = Registration.query.filter_by(session_id=ws.id, user_id=current_user.id).first()
    if not reg:
        reg = Registration(session_id=ws.id, user_id=current_user.id)
        db.session.add(reg)
        try:
            db.session.commit()
        except IntegrityError:          # double-click or race: the unique constraint stops it
            db.session.rollback()
            reg = Registration.query.filter_by(session_id=ws.id, user_id=current_user.id).one()

    raw = issue_code(reg)               # old active code is revoked, new one issued
    return render_template("code.html", code=raw, ws=ws,
                           ttl=current_app.config["CODE_TTL_SECONDS"])