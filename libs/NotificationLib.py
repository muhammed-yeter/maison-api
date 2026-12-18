from database import db

TYPES = ("ticket_reply", "order_status", "collection_drop")

ORDER_WORDS = {
    "pending": ("is waiting to be prepared", "We'll start on it shortly."),
    "processing": ("is being prepared", "We're picking and packing your pieces."),
    "shipped": ("is on its way", "Your parcel has left us."),
    "delivered": ("has been delivered", "We hope you enjoy every piece."),
    "cancelled": ("was cancelled", "Nothing will be sent for this order."),
}


def _clip(value: str, limit: int) -> str:
    value = " ".join((value or "").split())
    return value if len(value) <= limit else value[: limit - 1].rstrip() + "…"


def notify(user_id: int, kind: str, title: str, body: str = "", link: str = "") -> None:
    db.execute("INSERT INTO dbo.Notifications (user_id, type, title, body, link_url) VALUES (?, ?, ?, ?, ?)",
               user_id, kind, _clip(title, 160), _clip(body, 600), link[:300])


def notify_customers(kind: str, title: str, body: str = "", link: str = "") -> int:
    return db.execute(
        "INSERT INTO dbo.Notifications (user_id, type, title, body, link_url) "
        "SELECT id AS user_id, ?, ?, ?, ? FROM dbo.Users WHERE role = N'customer'",
        kind, _clip(title, 160), _clip(body, 600), link[:300])


def order_status(user_id: int, number: str, status: str, note: str = "") -> None:
    words, default_body = ORDER_WORDS.get(status, (f"is now {status}", ""))
    notify(user_id, "order_status", f"Order {number} {words}", note or default_body, f"/account/orders/{number}")


def ticket_reply(user_id: int, form_id: int, subject: str, reply: str) -> None:
    notify(user_id, "ticket_reply", f"New reply: {subject}", reply, f"/account/inbox/messages/{form_id}")


def collection_drop(name: str, collection_id: int, blurb: str) -> int:
    return notify_customers("collection_drop", f"New collection: {name}", blurb, f"/collections/{collection_id}")
