from __future__ import annotations

import uuid

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_user, logout_user

from ..extensions import db
from ..models import User
from .forms import LoginForm, RegisterForm


auth_bp = Blueprint("auth", __name__, template_folder="../templates")


@auth_bp.route("/signup", methods=["GET", "POST"])
@auth_bp.route("/register", methods=["GET", "POST"])
def signup():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = RegisterForm()
    if form.validate_on_submit():
        email = form.email.data.strip().lower()
        username = form.username.data.strip()

        existing_email = db.session.execute(
            db.select(User).where(User.email == email)
        ).scalar_one_or_none()
        if existing_email:
            flash("An account with that email already exists.", "error")
            return render_template("auth/signup.html", form=form)

        existing_username = db.session.execute(
            db.select(User).where(User.username == username)
        ).scalar_one_or_none()
        if existing_username:
            flash("That username is taken.", "error")
            return render_template("auth/signup.html", form=form)

        user = User(
            id=str(uuid.uuid4()),
            name=form.name.data.strip(),
            email=email,
            username=username,
            role=form.role.data,
        )
        user.set_password(form.password.data)

        db.session.add(user)
        db.session.commit()

        login_user(user)
        flash("Welcome! Your account is ready.", "success")
        return redirect(url_for("main.index"))

    return render_template("auth/signup.html", form=form)


@auth_bp.route("/login", methods=["GET", "POST"])
@auth_bp.route("/signin", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("main.index"))

    form = LoginForm()
    if form.validate_on_submit():
        identifier = form.identifier.data.strip()
        identifier_lower = identifier.lower()

        user = db.session.execute(
            db.select(User).where(
                (User.email == identifier_lower) | (User.username == identifier)
            )
        ).scalar_one_or_none()

        if not user or not user.check_password(form.password.data):
            flash("Invalid credentials.", "error")
            return render_template("auth/login.html", form=form)

        login_user(user)
        flash("Signed in successfully.", "success")

        next_url = request.args.get("next")
        return redirect(next_url or url_for("main.index"))

    return render_template("auth/login.html", form=form)


@auth_bp.post("/logout")
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("main.index"))
