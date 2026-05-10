from __future__ import annotations

from datetime import datetime
import getpass
from decimal import Decimal
import uuid

import click
from flask import current_app
from flask import Flask

from .extensions import db
from .models import Order, Product, Review, User


def register_cli(app: Flask) -> None:
    @app.cli.command("show-db")
    def show_db() -> None:
        """Print the database URL the app is using (password hidden)."""

        try:
            url = db.engine.url.render_as_string(hide_password=True)
        except Exception:
            url = str(current_app.config.get("SQLALCHEMY_DATABASE_URI"))

        click.echo(f"DB: {url}")

    @app.cli.command("init-db")
    def init_db() -> None:
        """Create all tables in the configured database."""

        db.create_all()
        click.echo("Database tables created (db.create_all).")

    @app.cli.command("create-admin")
    @click.option("--email", prompt=True)
    @click.option("--username", prompt=True)
    @click.option("--name", prompt=True)
    def create_admin(email: str, username: str, name: str) -> None:
        """Create an admin user (interactive)."""
        email_norm = email.strip().lower()
        username_norm = username.strip()

        existing_email = db.session.execute(
            db.select(User).where(User.email == email_norm)
        ).scalar_one_or_none()
        if existing_email:
            raise click.ClickException("Email already exists.")

        existing_username = db.session.execute(
            db.select(User).where(User.username == username_norm)
        ).scalar_one_or_none()
        if existing_username:
            raise click.ClickException("Username already exists.")

        password = getpass.getpass("Password (min 8 chars): ")
        if len(password) < 8:
            raise click.ClickException("Password too short.")

        user = User(id=str(uuid.uuid4()), name=name.strip(), email=email_norm, username=username_norm, role="admin")
        user.set_password(password)

        db.session.add(user)
        db.session.commit()

        click.echo("Admin created.")

    @app.cli.command("demo-purchase")
    @click.option("--username", required=True, help="Customer username (e.g. christian_g)")
    @click.option("--product-id", type=int, required=False, help="Product_ID to mark as purchased")
    @click.option("--product-title", required=False, help="Alternative to --product-id")
    @click.option("--qty", type=int, default=1, show_default=True)
    @click.option(
        "--reset-review/--no-reset-review",
        default=True,
        show_default=True,
        help="Delete existing review so you can re-demo submitting one",
    )
    def demo_purchase(
        username: str,
        product_id: int | None,
        product_title: str | None,
        qty: int,
        reset_review: bool,
    ) -> None:
        """Create/update a legacy `Orders` row so a customer can review a product.

        This does not create new DB tables; it only inserts into the existing legacy schema.
        """

        username_norm = username.strip()
        user = db.session.execute(db.select(User).where(User.username == username_norm)).scalar_one_or_none()
        if not user:
            raise click.ClickException(
                f"User '{username_norm}' not found. Create/login that account first, then re-run."
            )
        if user.role != "customer":
            raise click.ClickException("demo-purchase is for a customer account.")

        product: Product | None = None
        if product_id is not None:
            product = db.session.get(Product, int(product_id))
        elif product_title:
            product = (
                db.session.execute(db.select(Product).where(Product.title == product_title.strip()))
                .scalars()
                .first()
            )
        else:
            examples = db.session.execute(db.select(Product).order_by(Product.id.desc()).limit(10)).scalars().all()
            msg = "Provide --product-id or --product-title. Recent products:\n"
            for p in examples:
                msg += f"  - {p.id}: {p.title}\n"
            raise click.ClickException(msg.rstrip())

        if not product:
            raise click.ClickException("Product not found.")

        qty = max(1, int(qty))
        unit_price = Decimal(str(product.price or 0))
        total = unit_price * Decimal(qty)

        if reset_review:
            existing_review = db.session.get(Review, (str(user.id), int(product.id)))
            if existing_review:
                db.session.delete(existing_review)

        order = db.session.get(Order, (str(user.id), int(product.id)))
        now = datetime.utcnow().replace(microsecond=0)
        if order:
            order.items = qty
            order.total_price = total
            order.created_at = now
            order.status = "placed"
        else:
            order = Order(
                user_id=str(user.id),
                product_id=int(product.id),
                items=qty,
                total_price=total,
                created_at=now,
                status="placed",
            )
            db.session.add(order)

        db.session.commit()
        click.echo(
            f"OK: Marked purchased: username={user.username} product_id={product.id} title='{product.title}' qty={qty}"
        )


