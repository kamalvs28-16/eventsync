from flask import Blueprint, render_template, redirect, url_for, flash
from flask_login import login_user, logout_user, current_user, login_required
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField
from wtforms.validators import DataRequired, Length
from ..extensions import db
from ..models import User
from ..services.checkin_service import write_audit

bp = Blueprint("auth", __name__)


class LoginForm(FlaskForm):
    username = StringField("Username", validators=[DataRequired(), Length(max=40)])
    password = PasswordField("Password", validators=[DataRequired(), Length(max=128)])


@bp.get("/")
@login_required
def home():
    return render_template("home.html")


@bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("auth.home"))
    form = LoginForm()
    if form.validate_on_submit():
        username = form.username.data.strip()
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(form.password.data):
            login_user(user)
            write_audit(user.id, "login", f"user:{user.id}", None, "logged_in", "accepted")
            db.session.commit()
            return redirect(url_for("auth.home"))
        write_audit(None, "login", f"user:{username}", None, None, "rejected:bad_credentials")
        db.session.commit()
        # Same message for unknown user and wrong password (no user enumeration)
        flash("Invalid username or password.", "error")
    return render_template("login.html", form=form)


@bp.post("/logout")
@login_required
def logout():
    write_audit(current_user.id, "logout", f"user:{current_user.id}",
                "logged_in", "logged_out", "accepted")
    db.session.commit()
    logout_user()
    return redirect(url_for("auth.login"))