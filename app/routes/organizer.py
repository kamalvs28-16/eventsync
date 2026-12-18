from datetime import timedelta
from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import StringField, IntegerField
from wtforms.validators import DataRequired, Length, InputRequired, NumberRange
from ..extensions import db
from ..auth import role_required
from ..models import (Event, WorkshopSession, Registration, CheckinCode,
                      Checkin, User, AuditEntry, utcnow)
from ..services.checkin_service import write_audit

bp = Blueprint("organizer", __name__)


class SessionForm(FlaskForm):
    title = StringField("Title", validators=[DataRequired(), Length(max=100)])
    capacity = IntegerField("Capacity", validators=[InputRequired(), NumberRange(min=1, max=1000)])


@bp.route("/organizer", methods=["GET", "POST"])
@role_required("organizer")
def manage():
    form = SessionForm()
    if form.validate_on_submit():
        ev = Event.query.first()
        if ev is None:
            ev = Event(name="Workshop Day", created_by=current_user.id)
            db.session.add(ev)
            db.session.flush()
        s = WorkshopSession(event_id=ev.id, title=form.title.data.strip(),
                            starts_at=utcnow() + timedelta(hours=1),
                            capacity=form.capacity.data)
        db.session.add(s)
        db.session.flush()
        write_audit(current_user.id, "create_session", f"session:{s.id}",
                    None, f"capacity:{s.capacity}", "accepted")
        db.session.commit()
        flash("Session created.", "ok")
        return redirect(url_for("organizer.manage"))
    sessions = WorkshopSession.query.order_by(WorkshopSession.starts_at).all()
    return render_template("organizer.html", form=form, sessions=sessions)


@bp.get("/registrations")
@role_required("organizer")
def registrations():
    rows = (db.session.query(Registration, User.username, WorkshopSession.title)
            .join(User, User.id == Registration.user_id)
            .join(WorkshopSession, WorkshopSession.id == Registration.session_id)
            .order_by(Registration.id.desc()).limit(100).all())
    data = []
    for reg, username, title in rows:
        code = (CheckinCode.query.filter_by(registration_id=reg.id)
                .order_by(CheckinCode.id.desc()).first())
        checked = Checkin.query.filter_by(session_id=reg.session_id,
                                          user_id=reg.user_id).first() is not None
        data.append({"id": reg.id, "user": username, "session": title,
                     "code_status": code.status if code else "none",
                     "checked_in": checked})
    return render_template("registrations.html", rows=data)


@bp.post("/registrations/<int:reg_id>/revoke")
@role_required("organizer")
def revoke(reg_id):
    db.get_or_404(Registration, reg_id)
    n = (CheckinCode.query.filter_by(registration_id=reg_id, status="active")
         .update({"status": "revoked"}))
    write_audit(current_user.id, "revoke", f"registration:{reg_id}",
                "active", "revoked", "accepted" if n else "noop")
    db.session.commit()
    flash("Code revoked." if n else "No active code to revoke.", "ok" if n else "error")
    return redirect(url_for("organizer.registrations"))


@bp.get("/audit")
@role_required("organizer")
def audit():
    rows = (db.session.query(AuditEntry, User.username)
            .outerjoin(User, User.id == AuditEntry.actor_id)
            .order_by(AuditEntry.id.desc()).limit(100).all())
    return render_template("audit.html", rows=rows)