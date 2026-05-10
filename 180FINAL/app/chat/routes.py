from __future__ import annotations

from datetime import datetime, timezone

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import and_, or_

from ..extensions import db
from ..models import ChatMessage, User
from ..utils.authz import role_required


chat_bp = Blueprint("chat", __name__, template_folder="../templates")


def _other_party_id_for(current_id: str, msg: ChatMessage) -> str | None:
    sender_id = str(msg.sender_id or "")
    recipient_id = str(msg.recipient_id or "")

    if sender_id == current_id and recipient_id:
        return recipient_id
    if recipient_id == current_id and sender_id:
        return sender_id
    return None


@chat_bp.get("/messages")
@login_required
@role_required("customer", "vendor", "admin")
def inbox():
    me = str(current_user.id)

    # Infer conversations.
    msgs = (
        db.session.execute(
            db.select(ChatMessage)
            .where(or_(ChatMessage.sender_id == me, ChatMessage.recipient_id == me))
            .order_by(ChatMessage.raw_text.desc())
            .limit(200)
        )
        .scalars()
        .all()
    )

    other_ids: list[str] = []
    seen: set[str] = set()
    for m in msgs:
        other_id = _other_party_id_for(me, m)
        if not other_id or other_id in seen:
            continue
        seen.add(other_id)
        other_ids.append(other_id)

    users_by_id = {}
    if other_ids:
        users = (
            db.session.execute(db.select(User).where(User.id.in_(other_ids)))
            .scalars()
            .all()
        )
        users_by_id = {u.id: u for u in users}

    conversations = [{"user": users_by_id.get(uid), "user_id": uid} for uid in other_ids]
    return render_template("chat/inbox.html", conversations=conversations)


@chat_bp.get("/messages/vendor/<vendor_id>")
@login_required
@role_required("customer")
def vendor_thread(vendor_id: str):
    vendor = db.session.get(User, str(vendor_id))
    if not vendor or vendor.role != "vendor":
        abort(404)
    return redirect(url_for("chat.thread", other_user_id=vendor.id))


@chat_bp.get("/messages/<other_user_id>")
@login_required
@role_required("customer", "vendor", "admin")
def thread(other_user_id: str):
    me = str(current_user.id)
    other = db.session.get(User, str(other_user_id))
    if not other:
        abort(404)

    # Role check.
    if current_user.role != "admin":
        allowed = (
            (current_user.role == "customer" and other.role in {"vendor", "admin"})
            or (current_user.role == "vendor" and other.role in {"customer", "admin"})
        )
        if not allowed:
            abort(403)

    messages = (
        db.session.execute(
            db.select(ChatMessage)
            .where(
                or_(
                    and_(ChatMessage.sender_id == me, ChatMessage.recipient_id == other.id),
                    and_(ChatMessage.sender_id == other.id, ChatMessage.recipient_id == me),
                )
            )
            .order_by(ChatMessage.raw_text.asc())
        )
        .scalars()
        .all()
    )

    return render_template("chat/thread.html", other=other, messages=messages)


@chat_bp.post("/messages/<other_user_id>")
@login_required
@role_required("customer", "vendor", "admin")
def send(other_user_id: str):
    other = db.session.get(User, str(other_user_id))
    if not other:
        abort(404)

    body = (request.form.get("body") or "").strip()
    if not body:
        flash("Message cannot be empty.", "error")
        return redirect(url_for("chat.thread", other_user_id=other.id))

    # Prefix timestamp.
    ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
    raw_text = f"{ts}\n{body}"

    msg = ChatMessage(sender_id=str(current_user.id), recipient_id=str(other.id), raw_text=raw_text)
    db.session.add(msg)
    db.session.commit()
    return redirect(url_for("chat.thread", other_user_id=other.id))
