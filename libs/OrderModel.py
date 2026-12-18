from flask import current_app
from datetime import datetime, timedelta
from libs.NotificationLib import order_status
from libs.ResponseLib import ApiError
from utils.admin_util import like
from libs.site.SiteOrderModel import SiteOrderModel

STATUSES = ("pending", "processing", "shipped", "delivered", "cancelled")
MOVES = {
    "pending": ("processing", "shipped", "cancelled"),
    "processing": ("pending", "shipped", "cancelled"),
    "shipped": ("delivered",),
    "delivered": (),
    "cancelled": (),
}
SORTS = {
    "newest": "o.placed_at DESC, o.id DESC",
    "oldest": "o.placed_at ASC, o.id ASC",
    "total-desc": "o.total DESC, o.id DESC",
    "total-asc": "o.total ASC, o.id ASC",
}
NOT_FOUND = "That order doesn't exist."


def parse_day(value):
    try:
        return datetime.strptime(str(value or "")[:10], "%Y-%m-%d")
    except ValueError:
        return None


class OrderModel:
    def __init__(self):
        self.db = current_app.db

    def get_orders(self, *, status=None, q=None, day_from=None, day_to=None, sort=None, skip=0, limit=20) -> dict:
        where, params = [], []
        if day_from:
            where.append("o.placed_at >= ?")
            params.append(day_from)
        if day_to:
            where.append("o.placed_at < ?")
            params.append(day_to + timedelta(days=1))
        for word in (q or "").split()[:6]:
            pattern = like(word)
            where.append("(o.order_number LIKE ? OR o.email LIKE ? OR o.ship_first_name LIKE ? OR o.ship_last_name LIKE ?)")
            params += [pattern] * 4
        base = ("WHERE " + " AND ".join(where)) if where else ""
        counts = {s: 0 for s in STATUSES}
        for r in self.db.all(f"SELECT o.status, COUNT(*) AS N FROM dbo.Orders o {base} GROUP BY o.status", *params):
            counts[r["status"]] = r["N"]
        if status:
            where.append("o.status = ?")
            params.append(status)
        sql_where = ("WHERE " + " AND ".join(where)) if where else ""
        rows = self.db.all(
            "SELECT o.id AS order_id, o.order_number, o.placed_at, o.email, o.ship_first_name, o.ship_last_name, o.user_id, o.total, "
            "  o.currency, o.status, o.delivery, o.status_changed_at, o.promo_code, o.discount, "
            "  CAST(CASE WHEN o.status = N'cancelled' AND EXISTS (SELECT 1 FROM dbo.OrderStatusHistory h "
            "    WHERE h.order_id = o.id AND h.status = N'cancelled' AND h.changed_by_user_id = o.user_id) "
            "    THEN 1 ELSE 0 END AS BIT) AS by_customer, "
            "  (SELECT SUM(i.quantity) FROM dbo.OrderItems i WHERE i.order_id = o.id) AS items, COUNT(*) OVER () AS Total_ "
            f"FROM dbo.OrdersWithTotals o {sql_where} ORDER BY {SORTS.get(sort or '', SORTS['newest'])} "
            "OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
            *params, skip, limit,
        )
        return {
            "items": [{
                "id": r["order_id"], "number": r["order_number"], "placed_at": r["placed_at"], "email": r["email"],
                "customer_name": f"{r['ship_first_name']} {r['ship_last_name']}".strip(), "user_id": r["user_id"],
                "item_count": r["items"] or 0, "total": r["total"], "currency": (r["currency"] or "").strip(),
                "status": r["status"], "delivery": r["delivery"], "status_changed_at": r["status_changed_at"],
                "promo_code": r["promo_code"], "discount": r["discount"], "cancelled_by_customer": bool(r["by_customer"]),
            } for r in rows],
            "total": rows[0]["Total_"] if rows else 0, "skip": skip, "limit": limit, "status_counts": counts,
        }

    def get_order(self, number: str):
        found = SiteOrderModel()._load("order_number = ?", number)
        if not found:
            return None
        order = found[0]
        order["allowed_statuses"] = list(MOVES[order["status"]])
        order.pop("can_cancel", None)
        order["history"] = [{
            "status": h["status"], "note": h["note"], "changed_at": h["changed_at"],
            "changed_by": h["changed_by_name"] or None, "changed_by_user_id": h["changed_by_user_id"],
        } for h in self.db.all("SELECT * FROM dbo.OrderStatusHistory WHERE order_id = ? ORDER BY id", order["id"])]
        order["cancelled_by_customer"] = any(h["status"] == "cancelled" and h["changed_by_user_id"] is not None
                                           and h["changed_by_user_id"] == order["user_id"] for h in order["history"])
        order["customer"] = None
        if order["user_id"] is not None:
            u = self.db.one(
                "SELECT u.id AS user_id, u.email, u.first_name, u.last_name, u.phone, u.created_at, "
                "  (SELECT COUNT(*) FROM dbo.Orders o WHERE o.user_id = u.id) AS orders "
                "FROM dbo.Users u WHERE u.id = ?", order["user_id"])
            if u:
                order["customer"] = {"id": u["user_id"], "email": u["email"], "first_name": u["first_name"],
                                     "last_name": u["last_name"], "phone": u["phone"], "created_at": u["created_at"],
                                     "order_count": u["orders"]}
        return order

    def change_order_status(self, number: str, status: str, note: str, admin_id: int, admin_name: str) -> None:
        with self.db.transaction():
            o = self.db.one("SELECT id AS order_id, status, user_id, promo_code FROM dbo.Orders WITH (UPDLOCK, ROWLOCK) WHERE order_number = ?", number)
            if not o:
                raise ApiError(404, NOT_FOUND)
            current = o["status"]
            if status == current:
                raise ApiError(409, f"This order is already {status}.")
            if status not in MOVES[current]:
                if not MOVES[current]:
                    raise ApiError(409, f"This order is {current}, so its status can't change any more.")
                raise ApiError(409, f"A {current} order can't be marked {status}. "
                                    f"It can go to: {', '.join(MOVES[current])}.")
            if status == "cancelled":
                SiteOrderModel().restock_items(o["order_id"])
            self.db.execute("UPDATE dbo.Orders SET status = ? WHERE id = ?", status, o["order_id"])
            self.db.execute("INSERT INTO dbo.OrderStatusHistory (order_id, status, note, changed_by_user_id, changed_by_name) "
                       "VALUES (?, ?, ?, ?, ?)", o["order_id"], status, note, admin_id, admin_name[:170])
            if o["user_id"] is not None:
                order_status(o["user_id"], number, status, note)
