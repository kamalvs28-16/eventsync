import hmac
import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta
from flask import current_app
from sqlalchemy.exc import IntegrityError
from ..extensions import db
from ..models import (CheckinCode, Registration, Checkin,
                      WorkshopSession, AuditEntry, utcnow)

# Reason -> HTTP status, used later by the API
HTTP = {"invalid_code": 404, "revoked": 403, "expired": 410,
        "wrong_session": 409, "session_full": 409, "code_not_active": 409}


@dataclass
class Result:
    status: str                # checked_in | already_checked_in | rejected
    reason: str = ""
    http: int = 200
    checkin_id: int | None = None


def hash_code(raw: str) -> str:
    """Keyed hash so the raw code is never stored."""
    key = current_app.config["SECRET_KEY"].encode()
    return hmac.new(key, raw.strip().encode(), hashlib.sha256).hexdigest()


def write_audit(actor_id, action, entity, old, new, result):
    db.session.add(AuditEntry(actor_id=actor_id, action=action, entity=entity,
                              old_state=old, new_state=new, result=result))


def issue_code(registration) -> str:
    """Create a short-lived code. Returns the raw code ONCE; only its hash is stored."""
    CheckinCode.query.filter_by(registration_id=registration.id,
                                status="active").update({"status": "revoked"})
    raw = secrets.token_urlsafe(6)
    ttl = current_app.config["CODE_TTL_SECONDS"]
    db.session.add(CheckinCode(registration_id=registration.id,
                               code_hash=hash_code(raw),
                               expires_at=utcnow() + timedelta(seconds=ttl)))
    write_audit(registration.user_id, "issue_code",
                f"registration:{registration.id}", None, "active", "accepted")
    db.session.commit()
    return raw


def _existing(reg):
    return Checkin.query.filter_by(session_id=reg.session_id,
                                   user_id=reg.user_id).first()


def _reject(reason, actor_id, entity):
    write_audit(actor_id, "checkin", entity, None, None, f"rejected:{reason}")
    db.session.commit()
    return Result("rejected", reason, HTTP.get(reason, 400))


def _already(ci, actor_id):
    write_audit(actor_id, "checkin", f"checkin:{ci.id}", "checked_in",
                "checked_in", "idempotent_repeat")
    db.session.commit()
    return Result("already_checked_in", http=200, checkin_id=ci.id)


def check_in(raw_code, kiosk_session_id, kiosk_id, actor_id):
    entity = f"session:{kiosk_session_id}"

    # 1. Does the code exist?
    code = CheckinCode.query.filter_by(code_hash=hash_code(raw_code)).first()
    if code is None:
        return _reject("invalid_code", actor_id, entity)
    reg = code.registration

    # 2. Revoked by an organizer?
    if code.status == "revoked":
        return _reject("revoked", actor_id, entity)

    # 3. Right session for this kiosk?
    if reg.session_id != kiosk_session_id:
        return _reject("wrong_session", actor_id, entity)

    # 4. Idempotency: a repeat scan returns the ORIGINAL success,
    #    even if the code has expired in the meantime.
    existing = _existing(reg)
    if existing:
        return _already(existing, actor_id)

    # 5. Expired? (server time only)
    if code.expires_at <= utcnow():
        return _reject("expired", actor_id, entity)

    try:
        # 6. Atomic claim: only ONE concurrent request can flip active -> used
        claimed = (CheckinCode.query.filter_by(id=code.id, status="active")
                   .update({"status": "used"}, synchronize_session=False))
        if claimed != 1:
            db.session.rollback()
            winner = _existing(reg)
            if winner:
                return _already(winner, actor_id)
            return _reject("code_not_active", actor_id, entity)

        # 7. Capacity check inside the same transaction
        sess = (db.session.query(WorkshopSession)
                .filter_by(id=reg.session_id).with_for_update().one())
        taken = Checkin.query.filter_by(session_id=sess.id).count()
        if taken >= sess.capacity:
            db.session.rollback()          # also un-claims the code
            return _reject("session_full", actor_id, entity)

        # 8. Insert the check-in + audit entry in one commit
        ci = Checkin(session_id=sess.id, user_id=reg.user_id, kiosk_id=kiosk_id)
        db.session.add(ci)
        db.session.flush()
        write_audit(actor_id, "checkin", f"checkin:{ci.id}",
                    "code:active", "code:used", "accepted")
        db.session.commit()
        return Result("checked_in", http=201, checkin_id=ci.id)

    except IntegrityError:
        # The unique constraint (session_id, user_id) caught a race
        db.session.rollback()
        winner = _existing(reg)
        if winner:
            return _already(winner, actor_id)
        return _reject("conflict", actor_id, entity)