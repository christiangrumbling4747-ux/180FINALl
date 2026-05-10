from __future__ import annotations

from datetime import date, datetime

from flask import Blueprint, render_template, request
from sqlalchemy import func

from ..extensions import db
from ..models import Discount, Order, Product, Review, User

catalog_bp = Blueprint("catalog", __name__, template_folder="../templates")


@catalog_bp.get("/products")
def products_list():
    q = (request.args.get("q") or "").strip()
    vendor_q = (request.args.get("vendor") or "").strip()
    color = (request.args.get("color") or "").strip()
    size = (request.args.get("size") or "").strip()
    availability = (request.args.get("availability") or "").strip()  # in | out | all

    stmt = db.select(Product).join(User, Product.vendor_id == User.id).order_by(Product.id.desc())

    if q:
        like = f"%{q.lower()}%"
        stmt = stmt.where(
            func.lower(Product.title).like(like)
            | func.lower(func.coalesce(Product.description, "")).like(like)
        )

    if vendor_q:
        vlike = f"%{vendor_q.lower()}%"
        stmt = stmt.where(func.lower(User.username).like(vlike))

    if color:
        stmt = stmt.where(func.lower(func.coalesce(Product.colors, "")).like(f"%{color.lower()}%"))

    if size:
        stmt = stmt.where(func.lower(func.coalesce(Product.sizes, "")).like(f"%{size.lower()}%"))

    if availability == "in":
        stmt = stmt.where(Product.inventory > 0)
    elif availability == "out":
        stmt = stmt.where(Product.inventory <= 0)

    products = db.session.execute(stmt).scalars().all()

    discounts = db.session.execute(db.select(Discount)).scalars().all()
    discount_by_product_id = {d.product_id: d for d in discounts}

    return render_template(
        "catalog/products_list.html",
        products=products,
        discount_by_product_id=discount_by_product_id,
        today=date.today(),
        filters={
            "q": q,
            "vendor": vendor_q,
            "color": color,
            "size": size,
            "availability": availability or "all",
        },
    )


@catalog_bp.get("/products/<int:product_id>")
def product_detail(product_id: int):
    product = db.session.get(Product, product_id)
    if not product:
        return render_template("errors/404.html"), 404

    vendor = db.session.get(User, product.vendor_id)
    discount = db.session.execute(
        db.select(Discount).where(Discount.product_id == product_id).order_by(Discount.id.desc()).limit(1)
    ).scalar_one_or_none()

    review_sort = (request.args.get("sort") or "recent").strip()
    rating_filter = request.args.get("rating", type=int)

    reviews_stmt = db.select(Review).where(Review.product_id == product_id)

    if rating_filter is not None and 1 <= int(rating_filter) <= 10:
        reviews_stmt = reviews_stmt.where(Review.rating == int(rating_filter))
    else:
        rating_filter = None

    if review_sort == "rating_desc":
        reviews_stmt = reviews_stmt.order_by(Review.rating.desc(), Review.created_at.desc())
    elif review_sort == "rating_asc":
        reviews_stmt = reviews_stmt.order_by(Review.rating.asc(), Review.created_at.desc())
    else:
        review_sort = "recent"
        reviews_stmt = reviews_stmt.order_by(Review.created_at.desc())

    reviews = db.session.execute(reviews_stmt).scalars().all()

    avg_rating = db.session.execute(
        db.select(func.coalesce(func.avg(Review.rating), 0)).where(Review.product_id == product_id)
    ).scalar_one()
    review_count = db.session.execute(
        db.select(func.count()).select_from(Review).where(Review.product_id == product_id)
    ).scalar_one()

    from flask_login import current_user

    already_reviewed = False
    can_review = False
    purchased = False
    if current_user.is_authenticated and current_user.role == "customer":
        purchased = db.session.get(Order, (current_user.id, product_id)) is not None
        already_reviewed = (
            db.session.execute(
                db.select(Review)
                .where(Review.product_id == product_id, Review.user_id == current_user.id)
                .limit(1)
            ).first()
            is not None
        )
        can_review = purchased and (not already_reviewed)

    return render_template(
        "catalog/product_detail.html",
        product=product,
        vendor=vendor,
        discount=discount,
        today=date.today(),
        reviews=reviews,
        avg_rating=float(avg_rating or 0),
        review_count=int(review_count or 0),
        review_sort=review_sort,
        rating_filter=rating_filter,
        can_review=can_review,
        purchased=purchased,
        already_reviewed=already_reviewed,
    )
