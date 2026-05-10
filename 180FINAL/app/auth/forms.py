from __future__ import annotations

from flask_wtf import FlaskForm
from wtforms import PasswordField, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Email, Length, Regexp


_username_re = r"^[A-Za-z0-9_]{3,30}$"


class RegisterForm(FlaskForm):
    name = StringField(
        "Full name",
        validators=[DataRequired(), Length(min=2, max=120)],
        render_kw={"autocomplete": "name"},
    )
    email = StringField(
        "Email",
        validators=[DataRequired(), Email(), Length(max=255)],
        render_kw={"autocomplete": "email"},
    )
    username = StringField(
        "Username",
        validators=[
            DataRequired(),
            Length(min=3, max=30),
            Regexp(_username_re, message="Use 3-30 letters/numbers/_ only."),
        ],
        render_kw={"autocomplete": "username"},
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=8, max=72)],
        render_kw={"autocomplete": "new-password"},
    )

    # Role choice.
    role = SelectField(
        "Account type",
        choices=[("customer", "Customer"), ("vendor", "Vendor")],
        validators=[DataRequired()],
    )

    submit = SubmitField("Create account")


class LoginForm(FlaskForm):
    identifier = StringField(
        "Username or email",
        validators=[DataRequired(), Length(min=3, max=255)],
        render_kw={"autocomplete": "username"},
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(), Length(min=1, max=72)],
        render_kw={"autocomplete": "current-password"},
    )
    submit = SubmitField("Sign in")
