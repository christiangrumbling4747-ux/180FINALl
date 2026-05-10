from __future__ import annotations

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from ..extensions import db
from ..models import Order, Product, Review
from ..utils.authz import role_required


reviews_bp = Blueprint("reviews", __name__, template_folder="../templates")


def _user_purchased_product(*, user_id: str, product_id: int) -> bool:
    return db.session.get(Order, (str(user_id), int(product_id))) is not None


@reviews_bp.get("/reviews")
@login_required
@role_required("customer")
def my_reviews():
    reviews = (
        db.session.execute(
            db.select(Review)
            .where(Review.user_id == current_user.id)
            .order_by(Review.created_at.desc())
        )
        .scalars()
        .all()
    )
    return render_template("reviews/my_reviews.html", reviews=reviews)


@reviews_bp.post("/products/<int:product_id>/reviews")
@login_required
@role_required("customer")
def create_review(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        return redirect(url_for("catalog.products_list"))

    if not _user_purchased_product(user_id=str(current_user.id), product_id=product_id):
        flash("You can only review products you purchased.", "error")
        return redirect(url_for("catalog.product_detail", product_id=product_id))

    existing = db.session.get(Review, (str(current_user.id), int(product_id)))
    if existing:
        flash("You already reviewed this product.", "error")
        return redirect(url_for("catalog.product_detail", product_id=product_id))

    rating = request.form.get("rating", type=int)
    body = (request.form.get("body") or "").strip()

    if rating is None or not (1 <= int(rating) <= 10):
        flash("Please select a rating (1–10).", "error")
        return redirect(url_for("catalog.product_detail", product_id=product_id))

    if len(body) < 10:
        flash("Please write a short review (at least 10 characters).", "error")
        return redirect(url_for("catalog.product_detail", product_id=product_id))

    review = Review(
        user_id=str(current_user.id),
        product_id=int(product_id),
        rating=int(rating),
        body=body,
    )
    db.session.add(review)
    db.session.commit()

    flash("Review submitted.", "success")
    return redirect(url_for("catalog.product_detail", product_id=product_id))
