from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from pathlib import Path
import uuid

from flask import Blueprint, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from werkzeug.utils import secure_filename

from ..extensions import db
from ..models import Discount, Product, User
from ..utils.authz import role_required


manage_bp = Blueprint("manage", __name__, template_folder="../templates")


def _parse_decimal(raw: str | None) -> Decimal | None:
    if raw is None:
        return None
    txt = str(raw).strip()
    if not txt:
        return None
    try:
        return Decimal(txt)
    except Exception:
        return None


def _parse_int(raw: str | None) -> int | None:
    if raw is None:
        return None
    txt = str(raw).strip()
    if not txt:
        return None
    try:
        return int(txt)
    except Exception:
        return None


def _parse_dt(raw: str | None) -> datetime | None:
    if raw is None:
        return None
    txt = str(raw).strip()
    if not txt:
        return None
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(txt, fmt)
        except Exception:
            continue
    return None


def _can_edit_product(product: Product) -> bool:
    if current_user.role == "admin":
        return True
    return current_user.role == "vendor" and str(product.vendor_id) == str(current_user.id)


_ALLOWED_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}


def _save_uploaded_product_images() -> list[str]:
    files = request.files.getlist("image_files")
    if not files:
        return []

    upload_dir = Path(current_app.root_path) / "static" / "uploads" / "products"
    upload_dir.mkdir(parents=True, exist_ok=True)

    saved_urls: list[str] = []
    for f in files:
        if not f or not getattr(f, "filename", None):
            continue
        original = secure_filename(f.filename)
        ext = Path(original).suffix.lower()
        if ext not in _ALLOWED_IMAGE_EXTS:
            flash("Only image files are allowed (png/jpg/jpeg/gif/webp).", "error")
            continue

        name = f"{uuid.uuid4().hex}{ext}"
        dest = upload_dir / name
        f.save(dest)

        saved_urls.append(url_for("static", filename=f"uploads/products/{name}"))

    return saved_urls


@manage_bp.get("/manage/products")
@login_required
@role_required("vendor", "admin")
def products_list():
    stmt = db.select(Product).join(User, Product.vendor_id == User.id).order_by(Product.id.desc())
    if current_user.role == "vendor":
        stmt = stmt.where(Product.vendor_id == current_user.id)
    products = db.session.execute(stmt).scalars().all()

    discounts = db.session.execute(db.select(Discount)).scalars().all()
    discount_by_product_id = {d.product_id: d for d in discounts}

    return render_template(
        "manage/listings.html",
        products=products,
        discount_by_product_id=discount_by_product_id,
    )


@manage_bp.route("/manage/products/new", methods=["GET", "POST"])
@login_required
@role_required("vendor", "admin")
def product_new():
    vendors = []
    if current_user.role == "admin":
        vendors = (
            db.session.execute(db.select(User).where(User.role == "vendor").order_by(User.username.asc()))
            .scalars()
            .all()
        )

    if request.method == "POST":
        vendor_id = (request.form.get("vendor_id") or "").strip()
        if current_user.role == "vendor":
            vendor_id = str(current_user.id)
        if current_user.role == "admin":
            if not vendor_id:
                flash("Select a vendor.", "error")
                return render_template("manage/listing_form.html", mode="new", vendors=vendors)
            vendor = db.session.get(User, vendor_id)
            if not vendor or vendor.role != "vendor":
                flash("Invalid vendor.", "error")
                return render_template("manage/listing_form.html", mode="new", vendors=vendors)

        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        images_text = (request.form.get("images") or "").strip()
        uploaded_urls = _save_uploaded_product_images()
        if uploaded_urls:
            if images_text:
                images_text = images_text.rstrip() + "\n" + "\n".join(uploaded_urls)
            else:
                images_text = "\n".join(uploaded_urls)
        images = images_text or None
        warranty = (request.form.get("warranty") or "").strip() or None
        colors = (request.form.get("colors") or "").strip() or None
        sizes = (request.form.get("sizes") or "").strip() or None

        price = _parse_decimal(request.form.get("price"))
        inventory = _parse_int(request.form.get("inventory"))

        if len(title) < 2:
            flash("Title is required.", "error")
            return render_template("manage/listing_form.html", mode="new", vendors=vendors)
        if price is None or price < 0:
            flash("Enter a valid price.", "error")
            return render_template("manage/listing_form.html", mode="new", vendors=vendors)
        if inventory is None or inventory < 0:
            inventory = 0

        product = Product(
            vendor_id=vendor_id,
            title=title,
            description=description or None,
            price=price,
            images=images,
            warranty=warranty,
            colors=colors,
            sizes=sizes,
            inventory=inventory,
        )
        db.session.add(product)
        db.session.flush()

        discount_percent = _parse_decimal(request.form.get("discount_percent"))
        if discount_percent is not None and discount_percent > 0:
            disc = Discount(
                product_id=product.id,
                percent=discount_percent,
                start_date=_parse_dt(request.form.get("discount_start")),
                end_date=_parse_dt(request.form.get("discount_end")),
            )
            db.session.add(disc)

        db.session.commit()
        flash("Product created.", "success")
        return redirect(url_for("manage.products_list"))

    return render_template("manage/listing_form.html", mode="new", vendors=vendors)


@manage_bp.route("/manage/products/<int:product_id>/edit", methods=["GET", "POST"])
@login_required
@role_required("vendor", "admin")
def product_edit(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        return render_template("errors/404.html"), 404
    if not _can_edit_product(product):
        return render_template("errors/403.html"), 403

    vendors = []
    if current_user.role == "admin":
        vendors = (
            db.session.execute(db.select(User).where(User.role == "vendor").order_by(User.username.asc()))
            .scalars()
            .all()
        )

    discount = (
        db.session.execute(
            db.select(Discount).where(Discount.product_id == product.id).order_by(Discount.id.desc()).limit(1)
        )
        .scalars()
        .one_or_none()
    )

    if request.method == "POST":
        if current_user.role == "admin":
            vendor_id = (request.form.get("vendor_id") or "").strip()
            vendor = db.session.get(User, vendor_id) if vendor_id else None
            if not vendor or vendor.role != "vendor":
                flash("Invalid vendor.", "error")
                return render_template(
                    "manage/listing_form.html",
                    mode="edit",
                    product=product,
                    vendors=vendors,
                    discount=discount,
                )
            product.vendor_id = vendor.id

        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        images_text = (request.form.get("images") or "").strip()
        uploaded_urls = _save_uploaded_product_images()
        if uploaded_urls:
            if images_text:
                images_text = images_text.rstrip() + "\n" + "\n".join(uploaded_urls)
            else:
                images_text = "\n".join(uploaded_urls)
        images = images_text or None
        warranty = (request.form.get("warranty") or "").strip() or None
        colors = (request.form.get("colors") or "").strip() or None
        sizes = (request.form.get("sizes") or "").strip() or None
        price = _parse_decimal(request.form.get("price"))
        inventory = _parse_int(request.form.get("inventory"))

        if len(title) < 2:
            flash("Title is required.", "error")
            return render_template(
                "manage/listing_form.html",
                mode="edit",
                product=product,
                vendors=vendors,
                discount=discount,
            )
        if price is None or price < 0:
            flash("Enter a valid price.", "error")
            return render_template(
                "manage/listing_form.html",
                mode="edit",
                product=product,
                vendors=vendors,
                discount=discount,
            )
        if inventory is None or inventory < 0:
            inventory = 0

        product.title = title
        product.description = description or None
        product.price = price
        product.images = images
        product.warranty = warranty
        product.colors = colors
        product.sizes = sizes
        product.inventory = inventory

        if (request.form.get("clear_discount") or "").strip() == "1":
            if discount:
                db.session.delete(discount)
                discount = None
        else:
            discount_percent = _parse_decimal(request.form.get("discount_percent"))
            if discount_percent is not None and discount_percent > 0:
                if not discount:
                    discount = Discount(product_id=product.id, percent=discount_percent)
                    db.session.add(discount)
                discount.percent = discount_percent
                discount.start_date = _parse_dt(request.form.get("discount_start"))
                discount.end_date = _parse_dt(request.form.get("discount_end"))

        db.session.commit()
        flash("Product updated.", "success")
        return redirect(url_for("manage.products_list"))

    return render_template(
        "manage/listing_form.html",
        mode="edit",
        product=product,
        vendors=vendors,
        discount=discount,
    )


@manage_bp.post("/manage/products/<int:product_id>/delete")
@login_required
@role_required("vendor", "admin")
def product_delete(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        return render_template("errors/404.html"), 404
    if not _can_edit_product(product):
        return render_template("errors/403.html"), 403

    Discount.query.filter_by(product_id=product.id).delete()
    db.session.delete(product)
    db.session.commit()
    flash("Product deleted.", "success")
    return redirect(url_for("manage.products_list"))
