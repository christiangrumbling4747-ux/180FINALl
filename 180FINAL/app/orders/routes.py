from __future__ import annotations

from datetime import date
from decimal import Decimal

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import OperationalError

from ..extensions import db
from ..models import CartItem, Order, Product, UserAddress
from ..utils.authz import role_required

orders_bp = Blueprint("orders", __name__, template_folder="../templates")


def _get_cart_items() -> list[CartItem]:
    return (
        db.session.execute(
            db.select(CartItem)
            .where(CartItem.user_id == current_user.id)
            .order_by(CartItem.product_id.asc())
        )
        .scalars()
        .all()
    )


def _get_addresses() -> list[UserAddress]:
    try:
        return (
            db.session.execute(
                db.select(UserAddress)
                .where(UserAddress.user_id == current_user.id)
                .order_by(
                    UserAddress.is_default.desc(),
                    UserAddress.created_at.desc(),
                    UserAddress.id.desc(),
                )
            )
            .scalars()
            .all()
        )
    except OperationalError:
        db.session.rollback()
        flash("Saved addresses are not initialized. Run: flask init-db", "error")
        return []


def _set_default_address(*, address: UserAddress) -> None:
    db.session.execute(
        db.update(UserAddress)
        .where(UserAddress.user_id == address.user_id)
        .values(is_default=False)
    )
    address.is_default = True


def _selected_address_for_checkout(addresses: list[UserAddress]) -> UserAddress | None:
    if not addresses:
        return None
    for a in addresses:
        if a.is_default:
            return a
    return addresses[0]


@orders_bp.get("/checkout")
@login_required
@role_required("customer")
def checkout():
    items = _get_cart_items()

    grand_total = Decimal("0.00")
    for item in items:
        unit_price = Decimal(str(item.price or (item.product.price if item.product else 0) or 0))
        grand_total += unit_price * Decimal(int(item.quantity or 1))

    addresses = _get_addresses()
    selected = _selected_address_for_checkout(addresses)

    edit_address = None
    edit_id = request.args.get("edit_address_id", type=int)
    if edit_id:
        a = db.session.get(UserAddress, int(edit_id))
        if a and str(a.user_id) == str(current_user.id):
            edit_address = a

    return render_template(
        "orders/checkout.html",
        items=items,
        grand_total=grand_total,
        addresses=addresses,
        selected_address=selected,
        edit_address=edit_address,
    )


@orders_bp.post("/checkout/address/new")
@login_required
@role_required("customer")
def checkout_address_new():
    label = (request.form.get("label") or "").strip() or None
    line1 = (request.form.get("line1") or "").strip()
    line2 = (request.form.get("line2") or "").strip() or None
    city = (request.form.get("city") or "").strip()
    state = (request.form.get("state") or "").strip() or None
    postal_code = (request.form.get("postal_code") or "").strip() or None
    country = (request.form.get("country") or "").strip() or "US"
    set_default = (request.form.get("set_default") or "").strip() == "1"

    if len(line1) < 3 or len(city) < 2:
        flash("Please enter a valid address.", "error")
        return redirect(url_for("orders.checkout"))

    addr = UserAddress(
        user_id=str(current_user.id),
        label=label,
        line1=line1,
        line2=line2,
        city=city,
        state=state,
        postal_code=postal_code,
        country=country,
        is_default=False,
    )
    db.session.add(addr)
    db.session.flush()

    if set_default:
        _set_default_address(address=addr)
    else:
        has_default = (
            db.session.execute(
                db.select(UserAddress.id)
                .where(UserAddress.user_id == current_user.id, UserAddress.is_default.is_(True))
                .limit(1)
            ).first()
            is not None
        )
        if not has_default:
            _set_default_address(address=addr)

    db.session.commit()
    flash("Address saved.", "success")
    return redirect(url_for("orders.checkout"))


@orders_bp.post("/checkout/address/<int:address_id>/edit")
@login_required
@role_required("customer")
def checkout_address_edit(address_id: int):
    addr = db.session.get(UserAddress, int(address_id))
    if not addr or str(addr.user_id) != str(current_user.id):
        return redirect(url_for("orders.checkout"))

    label = (request.form.get("label") or "").strip() or None
    line1 = (request.form.get("line1") or "").strip()
    line2 = (request.form.get("line2") or "").strip() or None
    city = (request.form.get("city") or "").strip()
    state = (request.form.get("state") or "").strip() or None
    postal_code = (request.form.get("postal_code") or "").strip() or None
    country = (request.form.get("country") or "").strip() or "US"
    set_default = (request.form.get("set_default") or "").strip() == "1"

    if len(line1) < 3 or len(city) < 2:
        flash("Please enter a valid address.", "error")
        return redirect(url_for("orders.checkout", edit_address_id=addr.id))

    addr.label = label
    addr.line1 = line1
    addr.line2 = line2
    addr.city = city
    addr.state = state
    addr.postal_code = postal_code
    addr.country = country
    if set_default:
        _set_default_address(address=addr)

    db.session.commit()
    flash("Address updated.", "success")
    return redirect(url_for("orders.checkout"))


@orders_bp.post("/checkout/address/<int:address_id>/delete")
@login_required
@role_required("customer")
def checkout_address_delete(address_id: int):
    addr = db.session.get(UserAddress, int(address_id))
    if not addr or str(addr.user_id) != str(current_user.id):
        return redirect(url_for("orders.checkout"))

    was_default = bool(addr.is_default)
    db.session.delete(addr)
    db.session.flush()

    if was_default:
        remaining = (
            db.session.execute(
                db.select(UserAddress)
                .where(UserAddress.user_id == current_user.id)
                .order_by(UserAddress.created_at.desc(), UserAddress.id.desc())
            )
            .scalars()
            .all()
        )
        if remaining:
            _set_default_address(address=remaining[0])

    db.session.commit()
    flash("Address deleted.", "success")
    return redirect(url_for("orders.checkout"))


@orders_bp.post("/checkout/address/<int:address_id>/default")
@login_required
@role_required("customer")
def checkout_address_set_default(address_id: int):
    addr = db.session.get(UserAddress, int(address_id))
    if not addr or str(addr.user_id) != str(current_user.id):
        return redirect(url_for("orders.checkout"))

    _set_default_address(address=addr)
    db.session.commit()
    flash("Default address updated.", "success")
    return redirect(url_for("orders.checkout"))


@orders_bp.post("/checkout")
@login_required
@role_required("customer")
def place_order():
    address_id = request.form.get("address_id", type=int)
    try:
        addr = db.session.get(UserAddress, int(address_id)) if address_id else None
    except OperationalError:
        db.session.rollback()
        flash("Saved addresses are not initialized. Run: flask init-db", "error")
        return redirect(url_for("orders.checkout"))
    if not addr or str(addr.user_id) != str(current_user.id):
        flash("Please select a shipping address.", "error")
        return redirect(url_for("orders.checkout"))

    payment_method = (request.form.get("payment_method") or "").strip().lower()
    allowed_payment_methods = {"card", "paypal", "cod"}
    if payment_method not in allowed_payment_methods:
        flash("Please choose a valid payment method.", "error")
        return redirect(url_for("orders.checkout"))

    if payment_method == "card":
        card_name = (request.form.get("card_name") or "").strip()
        card_number_raw = (request.form.get("card_number") or "").strip()
        card_number = "".join(ch for ch in card_number_raw if ch.isdigit())
        card_exp_month_raw = (request.form.get("card_exp_month") or "").strip()
        card_exp_year_raw = (request.form.get("card_exp_year") or "").strip()
        card_cvv_raw = (request.form.get("card_cvv") or "").strip()
        card_cvv = "".join(ch for ch in card_cvv_raw if ch.isdigit())

        if not card_name:
            flash("Please enter the name on the card.", "error")
            return redirect(url_for("orders.checkout"))

        if len(card_number) < 13 or len(card_number) > 19:
            flash("Please enter a valid card number.", "error")
            return redirect(url_for("orders.checkout"))

        try:
            card_exp_month = int(card_exp_month_raw)
            card_exp_year = int(card_exp_year_raw)
        except ValueError:
            flash("Please enter a valid card expiration date.", "error")
            return redirect(url_for("orders.checkout"))

        if card_exp_month < 1 or card_exp_month > 12:
            flash("Please enter a valid card expiration month.", "error")
            return redirect(url_for("orders.checkout"))

        today = date.today()
        if card_exp_year < today.year or (card_exp_year == today.year and card_exp_month < today.month):
            flash("This card appears to be expired.", "error")
            return redirect(url_for("orders.checkout"))

        if card_exp_year > today.year + 25:
            flash("Please enter a valid card expiration year.", "error")
            return redirect(url_for("orders.checkout"))

        if len(card_cvv) not in (3, 4):
            flash("Please enter a valid CVV.", "error")
            return redirect(url_for("orders.checkout"))

    items = _get_cart_items()
    if not items:
        flash("Your cart is empty.", "error")
        return redirect(url_for("cart.view_cart"))

    created_count = 0

    for cart_item in items:
        product = cart_item.product
        if not product:
            continue

        available = int(product.inventory or 0)
        qty = min(int(cart_item.quantity or 1), available)
        if qty <= 0:
            flash(f"Out of stock: {product.title}.", "error")
            continue

        unit_price = Decimal(str(product.price or 0))
        total = unit_price * Decimal(qty)

        order = db.session.get(Order, (current_user.id, product.id))
        if order:
            order.items = qty
            order.total_price = total
            order.created_at = date.today()
            order.status = "placed"
        else:
            order = Order(
                user_id=current_user.id,
                product_id=product.id,
                items=qty,
                total_price=total,
                status="placed",
            )
            db.session.add(order)

        product.inventory = max(0, int(product.inventory or 0) - qty)
        db.session.delete(cart_item)
        created_count += 1

    db.session.commit()

    if created_count <= 0:
        flash("No items in your cart are available to order.", "error")
        return redirect(url_for("cart.view_cart"))

    flash(f"Order placed. Ship to: {addr.short}. Payment method: {payment_method}.", "success")
    return redirect(url_for("orders.customer_orders"))


@orders_bp.get("/orders")
@login_required
@role_required("customer")
def customer_orders():
    orders = (
        db.session.execute(
            db.select(Order)
            .where(Order.user_id == current_user.id)
            .order_by(Order.created_at.desc())
        )
        .scalars()
        .all()
    )
    return render_template("orders/customer_orders.html", orders=orders)


@orders_bp.get("/orders/<int:product_id>")
@login_required
@role_required("customer")
def customer_order_detail(product_id: int):
    order = db.session.get(Order, (current_user.id, product_id))
    if not order:
        return redirect(url_for("orders.customer_orders"))
    return render_template("orders/order_detail.html", order=order, mode="customer")


_ALLOWED_VENDOR_STATUSES = {
    "placed",
    "confirmed",
    "processing",
    "shipped",
    "complete",
    "rejected",
}


@orders_bp.get("/vendor/orders")
@login_required
@role_required("vendor", "admin")
def vendor_orders():
    stmt = db.select(Order).join(Product, Product.id == Order.product_id).order_by(Order.created_at.desc())
    if current_user.role == "vendor":
        stmt = stmt.where(Product.vendor_id == current_user.id)

    orders = db.session.execute(stmt).scalars().all()
    return render_template("orders/vendor_orders.html", orders=orders)


@orders_bp.get("/vendor/orders/<string:user_id>/<int:product_id>")
@login_required
@role_required("vendor", "admin")
def vendor_order_detail(user_id: str, product_id: int):
    order = db.session.get(Order, (user_id, product_id))
    if not order:
        return redirect(url_for("orders.vendor_orders"))

    product = order.product
    if current_user.role == "vendor" and product and product.vendor_id != current_user.id:
        return redirect(url_for("orders.vendor_orders"))

    return render_template(
        "orders/order_detail.html",
        order=order,
        mode="vendor",
        allowed_statuses=sorted(_ALLOWED_VENDOR_STATUSES),
    )


@orders_bp.post("/vendor/orders/<string:user_id>/<int:product_id>/status")
@login_required
@role_required("vendor", "admin")
def vendor_update_status(user_id: str, product_id: int):
    order = db.session.get(Order, (user_id, product_id))
    if not order:
        return redirect(url_for("orders.vendor_orders"))

    product = order.product
    if current_user.role == "vendor" and product and product.vendor_id != current_user.id:
        return redirect(url_for("orders.vendor_orders"))

    status = (request.form.get("status") or "").strip().lower()
    if status not in _ALLOWED_VENDOR_STATUSES:
        flash("Invalid status.", "error")
        return redirect(url_for("orders.vendor_order_detail", user_id=user_id, product_id=product_id))

    order.status = status
    db.session.commit()
    flash("Order status updated.", "success")
    return redirect(url_for("orders.vendor_order_detail", user_id=user_id, product_id=product_id))
