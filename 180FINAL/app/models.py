from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db, login_manager


class User(UserMixin, db.Model):
    """Maps to legacy SQL table `Users`."""

    __tablename__ = "Users"

    id = db.Column("User_ID", db.String(36), primary_key=True)

    username = db.Column("Username", db.String(50), unique=True, index=True, nullable=False)
    password_hash = db.Column("Password", db.String(255), nullable=False)
    email = db.Column("Email", db.String(100), unique=True, index=True, nullable=False)
    name = db.Column("Name", db.String(100), nullable=True)

    # legacy name is User_type
    role = db.Column("User_type", db.String(20), nullable=False, default="customer")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        stored = self.password_hash or ""
        if not stored:
            return False

        # Support both legacy plaintext passwords and Werkzeug-hashed passwords.
        try:
            if stored.startswith(("scrypt:", "pbkdf2:", "argon2:")):
                return check_password_hash(stored, password)
        except Exception:
            pass

        return stored == password


class Review(db.Model):
    """Maps to legacy SQL table `Reviews` (composite PK: User_ID + Product_ID)."""

    __tablename__ = "Reviews"

    user_id = db.Column("User_ID", db.String(36), db.ForeignKey("Users.User_ID"), primary_key=True)
    product_id = db.Column(
        "Product_ID", db.Integer, db.ForeignKey("Products.Product_ID"), primary_key=True
    )

    rating = db.Column("Rating", db.Integer, nullable=True)  # legacy is 1..10
    body = db.Column("Description", db.Text, nullable=True)
    images = db.Column("Images", db.Text, nullable=True)
    created_at = db.Column("Date", db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User")
    product = db.relationship("Product")


class Product(db.Model):
    """Maps to legacy SQL table `Products`."""

    __tablename__ = "Products"

    id = db.Column("Product_ID", db.Integer, primary_key=True, autoincrement=True)
    vendor_id = db.Column("User_ID", db.String(36), db.ForeignKey("Users.User_ID"), nullable=False, index=True)

    title = db.Column("Title", db.String(150), nullable=False, index=True)
    description = db.Column("Description", db.Text, nullable=True)
    price = db.Column("Price", db.Numeric(10, 2), nullable=False)
    images = db.Column("Images", db.Text, nullable=True)

    warranty = db.Column("Warranty", db.String(100), nullable=True)
    colors = db.Column("Colors", db.String(255), nullable=True)
    sizes = db.Column("Sizes", db.String(255), nullable=True)
    inventory = db.Column("Inventory", db.Integer, nullable=False, default=0)

    vendor = db.relationship("User")

    @property
    def primary_image_url(self) -> str | None:
        raw = (self.images or "").strip()
        if not raw:
            return None
        for line in raw.splitlines():
            url = line.strip()
            if url:
                return url
        return None


class Discount(db.Model):
    __tablename__ = "Discounts"

    id = db.Column("Discount_ID", db.Integer, primary_key=True, autoincrement=True)
    product_id = db.Column(
        "Product_ID", db.Integer, db.ForeignKey("Products.Product_ID"), nullable=False, index=True
    )
    percent = db.Column("Discount_Percent", db.Numeric(5, 2), nullable=False)
    start_date = db.Column("Start_Date", db.DateTime, nullable=True)
    end_date = db.Column("End_Date", db.DateTime, nullable=True)

    product = db.relationship("Product")

    @staticmethod
    def _as_date(value: object | None) -> date | None:
        if value is None:
            return None
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        if isinstance(value, str):
            for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y"):
                try:
                    return datetime.strptime(value, fmt).date()
                except Exception:
                    continue
        return None

    @property
    def start_date_date(self) -> date | None:
        return self._as_date(self.start_date)

    @property
    def end_date_date(self) -> date | None:
        return self._as_date(self.end_date)


class CartItem(db.Model):
    """Maps to legacy SQL table `Cart` (composite PK: User_ID + Product_ID)."""

    __tablename__ = "Cart"

    user_id = db.Column("User_ID", db.String(36), db.ForeignKey("Users.User_ID"), primary_key=True)
    product_id = db.Column(
        "Product_ID", db.Integer, db.ForeignKey("Products.Product_ID"), primary_key=True
    )

    product_name = db.Column("Product", db.String(150), nullable=True)
    price = db.Column("Price", db.Numeric(10, 2), nullable=True)
    total_price = db.Column("Total_Price", db.Numeric(10, 2), nullable=True)

    user = db.relationship("User")
    product = db.relationship("Product")

    @property
    def quantity(self) -> int:
        try:
            price = Decimal(str(self.price or 0))
            total = Decimal(str(self.total_price or 0))
            if price <= 0:
                return 1
            qty = int((total / price).quantize(Decimal("1")))
            return max(1, qty)
        except Exception:
            return 1


class Order(db.Model):
    """Maps to legacy SQL table `Orders` (composite PK: User_ID + Product_ID)."""

    __tablename__ = "Orders"

    user_id = db.Column("User_ID", db.String(36), db.ForeignKey("Users.User_ID"), primary_key=True)
    product_id = db.Column(
        "Product_ID", db.Integer, db.ForeignKey("Products.Product_ID"), primary_key=True
    )

    items = db.Column("Items", db.Integer, nullable=False, default=1)
    total_price = db.Column("Total_Price", db.Numeric(10, 2), nullable=True)
    created_at = db.Column("Date", db.DateTime, nullable=False, default=datetime.utcnow)
    status = db.Column("Status", db.String(30), nullable=False, default="pending")

    customer = db.relationship("User")
    product = db.relationship("Product")


class UserAddress(db.Model):
    __tablename__ = "UserAddresses"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    user_id = db.Column(
        "User_ID", db.String(36), db.ForeignKey("Users.User_ID"), nullable=False, index=True
    )

    label = db.Column("Label", db.String(60), nullable=True)
    line1 = db.Column("Line1", db.String(120), nullable=False)
    line2 = db.Column("Line2", db.String(120), nullable=True)
    city = db.Column("City", db.String(80), nullable=False)
    state = db.Column("State", db.String(80), nullable=True)
    postal_code = db.Column("Postal_Code", db.String(20), nullable=True)
    country = db.Column("Country", db.String(80), nullable=False, default="US")

    is_default = db.Column("Is_Default", db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column("Created_At", db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User")

    @property
    def short(self) -> str:
        parts: list[str] = [self.line1]
        if self.city:
            parts.append(self.city)
        if self.state:
            parts.append(self.state)
        if self.postal_code:
            parts.append(self.postal_code)
        return ", ".join(p for p in parts if p)


class Complaint(db.Model):
    """Maps to legacy SQL table `Complaints`.

    Legacy table has no declared PK; we use a composite mapper PK for ORM identity.
    """

    __tablename__ = "Complaints"

    user_id = db.Column("User_ID", db.String(36), db.ForeignKey("Users.User_ID"), nullable=False)
    title = db.Column("Title", db.String(150), nullable=True)
    description = db.Column("Description", db.Text, nullable=True)
    images = db.Column("Images", db.Text, nullable=True)
    demand = db.Column("Demand", db.Text, nullable=True)
    created_at = db.Column("Date", db.DateTime, nullable=False, default=datetime.utcnow)

    user = db.relationship("User")

    __mapper_args__ = {
        "primary_key": [user_id, created_at, title],
    }

    def _parse_images_payload(self) -> dict:
        raw = (self.images or "").strip()
        if not raw:
            return {}
        try:
            data = json.loads(raw)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {"images_raw": raw}

    def _write_images_payload(self, payload: dict) -> None:
        self.images = json.dumps(payload, ensure_ascii=False)

    @property
    def status(self) -> str:
        payload = self._parse_images_payload()
        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
        status = (meta.get("status") or "pending").strip().lower()
        return status or "pending"

    @property
    def admin_id(self) -> str | None:
        payload = self._parse_images_payload()
        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
        admin_id = meta.get("admin_id")
        return str(admin_id) if admin_id else None

    @property
    def resolution_note(self) -> str | None:
        payload = self._parse_images_payload()
        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}
        note = (meta.get("resolution_note") or "").strip()
        return note or None

    def set_meta(
        self,
        *,
        status: str | None = None,
        admin_id: str | None = None,
        resolution_note: str | None = None,
        product_id: int | None = None,
        product_title: str | None = None,
    ) -> None:
        payload = self._parse_images_payload()
        meta = payload.get("meta") if isinstance(payload.get("meta"), dict) else {}

        if status is not None:
            meta["status"] = status
        if admin_id is not None:
            meta["admin_id"] = admin_id
        if resolution_note is not None:
            meta["resolution_note"] = resolution_note

        payload["meta"] = meta

        if product_id is not None:
            payload["product_id"] = int(product_id)
        if product_title is not None:
            payload["product_title"] = product_title

        self._write_images_payload(payload)


class ChatMessage(db.Model):
    """Maps to legacy SQL table `Chat`.

    Legacy table has no declared PK; we use a composite mapper PK.
    """

    __tablename__ = "Chat"

    # Legacy mapping: User_ID=sender_id, Images=recipient_id, Text=ISO timestamp + message body.
    sender_id = db.Column("User_ID", db.String(36), db.ForeignKey("Users.User_ID"), nullable=False)
    raw_text = db.Column("Text", db.Text, nullable=True)
    recipient_id = db.Column("Images", db.Text, nullable=True)

    user = db.relationship("User")

    __mapper_args__ = {
        "primary_key": [sender_id, recipient_id, raw_text],
    }

    @property
    def created_at(self) -> datetime | None:
        raw = (self.raw_text or "").strip()
        if not raw:
            return None
        first_line = raw.splitlines()[0].strip()

        # Stored as ISO timestamp, possibly with timezone.
        try:
            return datetime.fromisoformat(first_line.replace("Z", "+00:00"))
        except Exception:
            return None

    @property
    def body(self) -> str:
        raw = self.raw_text or ""
        if not raw:
            return ""

        parts = raw.splitlines()
        if len(parts) >= 2:
            return "\n".join(parts[1:]).strip()
        return raw.strip()


@login_manager.user_loader
def load_user(user_id: str) -> User | None:
    if not user_id:
        return None
    return db.session.get(User, str(user_id))
