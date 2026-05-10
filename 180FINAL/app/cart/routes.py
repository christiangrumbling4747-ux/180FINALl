from __future__ import annotations

from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import CartItem, Product
from ..utils.authz import role_required

cart_bp = Blueprint("cart", __name__, template_folder="../templates")


@cart_bp.get("/cart")
@login_required
@role_required("customer")
def view_cart():
    items = (
        db.session.execute(
            db.select(CartItem)
            .where(CartItem.user_id == current_user.id)
            .order_by(CartItem.product_id.asc())
        )
        .scalars()
        .all()
    )

    total = Decimal("0.00")
    for item in items:
        unit_price = Decimal(str(item.price or (item.product.price if item.product else 0) or 0))
        qty = int(item.quantity or 1)
        total += unit_price * qty

    return render_template("cart/view.html", items=items, total=total)


@cart_bp.post("/cart/add")
@login_required
@role_required("customer")
def add_to_cart():
    product_id = request.form.get("product_id", type=int)
    quantity = request.form.get("quantity", type=int, default=1)
    quantity = max(1, min(quantity, 999))

    product = db.session.get(Product, product_id) if product_id else None
    if not product:
        flash("Please select a valid product.", "error")
        return redirect(request.referrer or url_for("catalog.products_list"))

    available = int(product.inventory or 0)
    if available <= 0:
        flash("That product is out of stock.", "error")
        return redirect(url_for("catalog.product_detail", product_id=product.id))

    purchase_qty = min(quantity, available)

    existing = db.session.get(CartItem, (current_user.id, product.id))

    unit_price = Decimal(str(product.price or 0))

    if existing:
        new_qty = min(existing.quantity + purchase_qty, available)
        existing.product_name = product.title
        existing.price = unit_price
        existing.total_price = unit_price * Decimal(new_qty)
        db.session.commit()
        flash("Cart updated.", "success")
    else:
        item = CartItem(
            user_id=current_user.id,
            product_id=product.id,
            product_name=product.title,
            price=unit_price,
            total_price=unit_price * Decimal(purchase_qty),
        )
        db.session.add(item)
        db.session.commit()
        flash("Added to cart.", "success")

    return redirect(url_for("cart.view_cart"))


@cart_bp.post("/cart/item/<int:product_id>/update")
@login_required
@role_required("customer")
def update_item(product_id: int):
    item = db.session.get(CartItem, (current_user.id, product_id))
    if not item:
        return redirect(url_for("cart.view_cart"))

    quantity = request.form.get("quantity", type=int, default=item.quantity)
    quantity = max(1, min(quantity, 999))

    product = item.product
    available = int(product.inventory or 0) if product else 999

    if available <= 0:
        flash("That item is now out of stock.", "error")
        db.session.delete(item)
        db.session.commit()
        return redirect(url_for("cart.view_cart"))

    new_qty = min(quantity, available)

    unit_price = Decimal(str(item.price or (product.price if product else 0) or 0))
    item.total_price = unit_price * Decimal(new_qty)
    db.session.commit()
    flash("Quantity updated.", "success")
    return redirect(url_for("cart.view_cart"))


@cart_bp.post("/cart/item/<int:product_id>/delete")
@login_required
@role_required("customer")
def delete_item(product_id: int):
    item = db.session.get(CartItem, (current_user.id, product_id))
    if item:
        db.session.delete(item)
        db.session.commit()
        flash("Item removed.", "success")
    return redirect(url_for("cart.view_cart"))


@cart_bp.post("/cart/clear")
@login_required
@role_required("customer")
def clear_cart():
    CartItem.query.filter_by(user_id=current_user.id).delete()
    db.session.commit()
    flash("Cart cleared.", "success")
    return redirect(url_for("cart.view_cart"))
