from functools import wraps
from flask import abort
from flask_login import current_user
from .extensions import db, login_manager
from .models import AuditEntry


def role_required(*roles):
    """Server-side role check. Hiding a button is never enough."""
    def deco(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            if not current_user.is_authenticated:
                return login_manager.unauthorized()
            if current_user.role not in roles:
                db.session.add(AuditEntry(actor_id=current_user.id, action="access",
                                          entity=fn.__name__, result="denied_403"))
                db.session.commit()
                abort(403)
            return fn(*args, **kwargs)
        return wrapper
    return deco