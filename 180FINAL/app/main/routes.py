from __future__ import annotations

from flask import Blueprint, render_template

from ..extensions import db
from ..models import Product


main_bp = Blueprint("main", __name__, template_folder="../templates")


@main_bp.get("/")
def index():
    products = db.session.execute(db.select(Product).order_by(Product.id.desc()).limit(8)).scalars().all()
    return render_template("main/index.html", products=products)
