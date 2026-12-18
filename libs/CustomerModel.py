from flask import current_app

from libs.ResponseLib import ApiError
from libs.site.SiteAddressModel import SiteAddressModel
from libs.site.SiteOrderModel import SiteOrderModel
from libs.site.SiteUser import SiteUser, to_dto
from utils.admin_util import like


ROLES = ("customer", "admin")


SORTS = {
    "newest": "u.created_at DESC, u.id DESC",
    "oldest": "u.created_at ASC, u.id ASC",
    "name": "u.last_name ASC, u.first_name ASC, u.id ASC",
    "spent-desc": "s.spent DESC, u.id DESC",
    "orders-desc": "s.orders DESC, u.id DESC",
}


STATS = ("OUTER APPLY (SELECT COUNT(*) AS orders, "
         "  SUM(CASE WHEN o.status <> N'cancelled' THEN o.total ELSE 0 END) AS spent, "
         "  MAX(o.placed_at) AS last_order_at, MIN(o.placed_at) AS first_order_at "
         "  FROM dbo.OrdersWithTotals o WHERE o.user_id = u.id) s")


NOT_FOUND = "That customer doesn't exist."


class CustomerModel:
    def __init__(self):
        self.db = current_app.db

    def get_customers(self, *, q=None, role=None, blocked=None, sort=None, skip=0, limit=20) -> dict:
        where, params = [], []
        if blocked is not None:
            where.append("u.is_blocked = ?")
            params.append(1 if blocked else 0)
        if role:
            where.append("u.role = ?")
            params.append(role)
        for word in (q or "").split()[:6]:
            pattern = like(word)
            where.append("(u.email LIKE ? OR u.first_name LIKE ? OR u.last_name LIKE ? OR u.phone LIKE ?)")
            params += [pattern] * 4
        sql_where = ("WHERE " + " AND ".join(where)) if where else ""
        rows = self.db.all(
            f"SELECT u.id AS user_id, u.email, u.first_name, u.last_name, u.phone, u.role, u.created_at, u.is_blocked, "
            f"  CAST(CASE WHEN EXISTS (SELECT 1 FROM dbo.NewsletterSubscriptions n WHERE n.email = u.email) THEN 1 ELSE 0 END AS BIT) AS newsletter, "
            f"  COALESCE(s.orders, 0) AS orders, COALESCE(s.spent, 0) AS spent, s.last_order_at, COUNT(*) OVER () AS total "
            f"FROM dbo.Users u {STATS} {sql_where} ORDER BY {SORTS.get(sort or '', SORTS['newest'])} "
            f"OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
            *params, skip, limit,
        )
        return {
            "items": [{
                "id": r["user_id"], "email": r["email"], "first_name": r["first_name"], "last_name": r["last_name"],
                "phone": r["phone"], "role": r["role"], "newsletter": bool(r["newsletter"]), "created_at": r["created_at"],
                "blocked": bool(r["is_blocked"]),
                "order_count": r["orders"], "total_spent": r["spent"], "last_order_at": r["last_order_at"],
            } for r in rows],
            "total": rows[0]["total"] if rows else 0, "skip": skip, "limit": limit,
        }

    def get_customer(self, user_id: int):
        row = SiteUser().get_user(user_id)
        if not row:
            return None
        s = self.db.one(f"SELECT s.* FROM (SELECT ? AS id) u {STATS}", user_id)
        orders, spent = s["orders"] or 0, s["spent"] or 0
        not_cancelled = self.db.scalar("SELECT COUNT(*) FROM dbo.Orders WHERE user_id = ? AND status <> N'cancelled'", user_id) or 0
        block = self.db.one("SELECT is_blocked, blocked_at, blocked_reason FROM dbo.Users WHERE id = ?", user_id)
        return {
            "user": to_dto(row),
            "block": {"blocked": bool(block["is_blocked"]), "blocked_at": block["blocked_at"], "reason": block["blocked_reason"]},
            "addresses": SiteAddressModel().get_addresses(user_id),
            "orders": SiteOrderModel().get_orders(user_id),
            "stats": {
                "order_count": orders, "total_spent": spent,
                "average_order": round(spent / not_cancelled, 2) if not_cancelled else 0,
                "first_order_at": s["first_order_at"], "last_order_at": s["last_order_at"],
            },
        }

    def change_role(self, user_id: int, role: str, admin_id: int) -> None:
        if user_id == admin_id and role != "admin":
            raise ApiError(409, "You can't remove your own admin access. Ask another admin to do it.")
        with self.db.transaction():
            if role == "admin" and self.db.scalar("SELECT is_blocked FROM dbo.Users WHERE id = ?", user_id):
                raise ApiError(409, "This account is blocked. Unblock it before making it an admin.")
            if self.db.execute("UPDATE dbo.Users SET role = ?, updated_at = SYSUTCDATETIME() WHERE id = ?", role, user_id) != 1:
                raise ApiError(404, NOT_FOUND)


    def block_customer(self, user_id: int, blocked: bool, reason: str, admin_id: int) -> None:
        if user_id == admin_id:
            raise ApiError(409, "You can't block your own account.")
        with self.db.transaction():
            u = self.db.one("SELECT role FROM dbo.Users WITH (UPDLOCK, ROWLOCK) WHERE id = ?", user_id)
            if not u:
                raise ApiError(404, NOT_FOUND)
            if blocked and u["role"] == "admin":
                raise ApiError(409, "This account is an admin. Change its role to customer before blocking it.")
            if blocked:
                self.db.execute("UPDATE dbo.Users SET blocked_at = COALESCE(blocked_at, SYSUTCDATETIME()), "
                           "blocked_reason = ?, updated_at = SYSUTCDATETIME() WHERE id = ?", reason, user_id)
                self.db.execute("DELETE FROM dbo.UserSessions WHERE user_id = ?", user_id)
            else:
                self.db.execute("UPDATE dbo.Users SET blocked_at = NULL, blocked_reason = N'', "
                           "updated_at = SYSUTCDATETIME() WHERE id = ?", user_id)
