from flask import Blueprint, render_template
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import SelectField, StringField
from wtforms.validators import DataRequired, Length
from ..auth import role_required
from ..models import WorkshopSession
from ..services.checkin_service import check_in

bp = Blueprint("checker", __name__)


class KioskForm(FlaskForm):
    session_id = SelectField("Session", coerce=int)
    code = StringField("Code", validators=[DataRequired(), Length(max=32)])


@bp.route("/kiosk", methods=["GET", "POST"])
@role_required("checker", "organizer")
def kiosk():
    form = KioskForm()
    form.session_id.choices = [
        (s.id, s.title)
        for s in WorkshopSession.query.order_by(WorkshopSession.starts_at)
    ]
    result = None
    if form.validate_on_submit():
        result = check_in(form.code.data, form.session_id.data,
                          kiosk_id=current_user.username, actor_id=current_user.id)
        form.code.data = ""             # clear the box for the next scan
    return render_template("kiosk.html", form=form, result=result)