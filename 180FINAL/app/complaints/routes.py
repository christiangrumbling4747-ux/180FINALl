from __future__ import annotations

import json
from datetime import datetime

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Complaint, Order, Product
from ..utils.authz import role_required


complaints_bp = Blueprint("complaints", __name__, template_folder="../templates")


_ALLOWED_STATUSES = {"pending", "confirmed", "processing", "complete", "rejected"}

_DT_FMT = "%Y-%m-%d %H:%M:%S"


def _payload(complaint: Complaint) -> dict:
    raw = (complaint.images or "").strip()
    if not raw:
        return {}
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _parse_created_at(raw: str | None) -> datetime | None:
    if not raw:
        return None
    try:
        return datetime.strptime(raw, _DT_FMT)
    except Exception:
        return None


def _complaint_url(complaint: Complaint) -> str:
    return url_for(
        "complaints.complaint_detail",
        user_id=str(complaint.user_id),
        created_at=complaint.created_at.strftime(_DT_FMT) if complaint.created_at else "",
        title=(complaint.title or ""),
    )


@complaints_bp.get("/complaints")
@login_required
@role_required("customer")
def customer_complaints():
    complaints = (
        db.session.execute(
            db.select(Complaint)
            .where(Complaint.user_id == current_user.id)
            .order_by(Complaint.created_at.desc())
        )
        .scalars()
        .all()
    )
    items = []
    for c in complaints:
        p = _payload(c)
        items.append(
            {
                "complaint": c,
                "detail_url": _complaint_url(c),
                "product_id": p.get("product_id"),
                "product_title": p.get("product_title"),
                "reason": p.get("reason"),
            }
        )
    return render_template("complaints/customer_list.html", items=items)


@complaints_bp.get("/complaints/new/<int:product_id>")
@login_required
@role_required("customer")
def new_complaint(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        return redirect(url_for("orders.customer_orders"))

    order = db.session.get(Order, (current_user.id, product_id))
    if not order:
        return redirect(url_for("orders.customer_orders"))

    return render_template(
        "complaints/new.html",
        order=order,
        product=product,
        reasons=["damaged", "wrong_item", "missing_parts", "late", "other"],
    )


@complaints_bp.post("/complaints/new/<int:product_id>")
@login_required
@role_required("customer")
def create_complaint(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        return redirect(url_for("orders.customer_orders"))

    order = db.session.get(Order, (current_user.id, product_id))
    if not order:
        return redirect(url_for("orders.customer_orders"))

    reason = (request.form.get("reason") or "other").strip().lower()
    if reason not in {"damaged", "wrong_item", "missing_parts", "late", "other"}:
        reason = "other"

    title = (request.form.get("title") or "").strip()
    if len(title) < 3:
        flash("Please enter a complaint title (at least 3 characters).", "error")
        return redirect(url_for("complaints.new_complaint", product_id=product_id))

    demand = (request.form.get("demand") or "").strip().lower()
    if demand not in {"return", "refund", "warranty"}:
        flash("Please choose a valid demand (return/refund/warranty).", "error")
        return redirect(url_for("complaints.new_complaint", product_id=product_id))

    description = (request.form.get("description") or "").strip()
    if len(description) < 10:
        flash("Please describe the issue (at least 10 characters).", "error")
        return redirect(url_for("complaints.new_complaint", product_id=product_id))

    now = datetime.utcnow().replace(microsecond=0)
    complaint = Complaint(
        user_id=str(current_user.id),
        title=title,
        demand=demand,
        description=description,
        created_at=now,
    )

    payload = {
        "meta": {"status": "pending"},
        "product_id": int(product.id),
        "product_title": product.title,
        "reason": reason,
    }
    complaint.images = json.dumps(payload, ensure_ascii=False)

    db.session.add(complaint)
    db.session.commit()

    flash("Complaint submitted.", "success")
    return redirect(_complaint_url(complaint))


@complaints_bp.get("/complaints/detail")
@login_required
def complaint_detail():
    user_id = (request.args.get("user_id") or "").strip()
    created_at = _parse_created_at(request.args.get("created_at"))
    title = request.args.get("title")
    title = title if title is not None else ""

    if not user_id or not created_at:
        return redirect(url_for("main.index"))

    complaint = db.session.get(Complaint, (user_id, created_at, title))
    if not complaint:
        return redirect(url_for("main.index"))

    payload = _payload(complaint)
    product_id = payload.get("product_id")
    product = db.session.get(Product, int(product_id)) if product_id else None

    if current_user.role == "customer" and str(complaint.user_id) != str(current_user.id):
        return redirect(url_for("complaints.customer_complaints"))

    if current_user.role == "vendor":
        if not product or str(product.vendor_id) != str(current_user.id):
            return redirect(url_for("orders.vendor_orders"))

    return render_template(
        "complaints/detail.html",
        complaint=complaint,
        mode=current_user.role,
        allowed_statuses=sorted(_ALLOWED_STATUSES),
        product=product,
        product_title=payload.get("product_title") or (product.title if product else None),
        reason=payload.get("reason"),
        update_url=url_for(
            "complaints.update_complaint_status",
            user_id=str(complaint.user_id),
            created_at=complaint.created_at.strftime(_DT_FMT) if complaint.created_at else "",
            title=(complaint.title or ""),
        ),
        back_url=(
            url_for("complaints.vendor_complaints")
            if current_user.role in {"vendor", "admin"}
            else url_for("complaints.customer_complaints")
        ),
    )


@complaints_bp.get("/vendor/complaints")
@login_required
@role_required("vendor", "admin")
def vendor_complaints():
    complaints = (
        db.session.execute(db.select(Complaint).order_by(Complaint.created_at.desc()))
        .scalars()
        .all()
    )

    product_ids: set[int] = set()
    payloads: list[tuple[Complaint, dict]] = []
    for c in complaints:
        p = _payload(c)
        payloads.append((c, p))
        try:
            if p.get("product_id") is not None:
                product_ids.add(int(p.get("product_id")))
        except Exception:
            pass

    product_by_id: dict[int, Product] = {}
    if product_ids:
        products = db.session.execute(
            db.select(Product).where(Product.id.in_(sorted(product_ids)))
        ).scalars().all()
        product_by_id = {int(pr.id): pr for pr in products}

    items = []
    for c, p in payloads:
        pid = None
        try:
            pid = int(p.get("product_id")) if p.get("product_id") is not None else None
        except Exception:
            pid = None
        product = product_by_id.get(pid) if pid is not None else None

        if current_user.role == "vendor":
            if not product or str(product.vendor_id) != str(current_user.id):
                continue

        items.append(
            {
                "complaint": c,
                "detail_url": _complaint_url(c),
                "product_id": pid,
                "product_title": p.get("product_title") or (product.title if product else None),
                "customer_username": c.user.username if c.user else str(c.user_id),
            }
        )

    return render_template("complaints/vendor_list.html", items=items)


@complaints_bp.post("/complaints/status")
@login_required
@role_required("vendor", "admin")
def update_complaint_status():
    user_id = (request.args.get("user_id") or "").strip()
    created_at = _parse_created_at(request.args.get("created_at"))
    title = request.args.get("title")
    title = title if title is not None else ""

    if not user_id or not created_at:
        return redirect(url_for("complaints.vendor_complaints"))

    complaint = db.session.get(Complaint, (user_id, created_at, title))
    if not complaint:
        return redirect(url_for("complaints.vendor_complaints"))

    payload = _payload(complaint)
    product_id = payload.get("product_id")
    product = db.session.get(Product, int(product_id)) if product_id else None

    if current_user.role == "vendor":
        if not product or str(product.vendor_id) != str(current_user.id):
            return redirect(url_for("complaints.vendor_complaints"))

    status = (request.form.get("status") or "").strip().lower()
    if status not in _ALLOWED_STATUSES:
        flash("Invalid status.", "error")
        return redirect(_complaint_url(complaint))

    resolution_note = (request.form.get("resolution_note") or "").strip()

    complaint.set_meta(
        status=status,
        resolution_note=resolution_note or None,
        admin_id=(str(current_user.id) if current_user.role == "admin" else None),
    )

    db.session.commit()
    flash("Complaint updated.", "success")
    return redirect(_complaint_url(complaint))
