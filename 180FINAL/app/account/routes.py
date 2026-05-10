from __future__ import annotations

from flask import Blueprint, redirect, render_template, url_for
from flask_login import current_user, login_required

from ..utils.authz import role_required


account_bp = Blueprint("account", __name__, template_folder="../templates")


@account_bp.get("/account")
@login_required
def my_account():
    return render_template("account/my_account.html")


@account_bp.get("/dashboard")
@login_required
def dashboard_root():
    if current_user.role == "admin":
        return redirect(url_for("account.admin_dashboard"))
    if current_user.role == "vendor":
        return redirect(url_for("account.vendor_dashboard"))
    return redirect(url_for("account.customer_dashboard"))


@account_bp.get("/dashboard/customer")
@login_required
@role_required("customer")
def customer_dashboard():
    return render_template("dashboard/customer.html")


@account_bp.get("/dashboard/vendor")
@login_required
@role_required("vendor")
def vendor_dashboard():
    return render_template("dashboard/vendor.html")


@account_bp.get("/dashboard/admin")
@login_required
@role_required("admin")
def admin_dashboard():
    return render_template("dashboard/admin.html")
