import csv
import io

from flask import current_app

from libs.ResponseLib import ApiError
from utils.admin_util import like


def _safe_cell(value) -> str:
    s = "" if value is None else str(value)
    return "'" + s if s[:1] in ("=", "+", "-", "@", "\t", "\r") else s


class NewsletterModel:
    def __init__(self):
        self.db = current_app.db

    def _where(self, q):
        where, params = [], []
        for word in (q or "").split()[:6]:
            where.append("n.email LIKE ?")
            params.append(like(word))
        return ("WHERE " + " AND ".join(where)) if where else "", params

    def get_subscribers(self, *, q=None, skip=0, limit=50) -> dict:
        sql_where, params = self._where(q)
        rows = self.db.all(
            "SELECT n.id AS subscription_id, n.email, n.created_at, u.id AS user_id, u.first_name, u.last_name, COUNT(*) OVER () AS total "
            f"FROM dbo.NewsletterSubscriptions n LEFT JOIN dbo.Users u ON u.email = n.email {sql_where} "
            "ORDER BY n.created_at DESC, n.id DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
            *params, skip, limit)
        return {
            "items": [{"id": r["subscription_id"], "email": r["email"], "subscribed_at": r["created_at"],
                       "customer": {"id": r["user_id"], "name": f"{r['first_name']} {r['last_name']}".strip()}
                       if r["user_id"] is not None else None} for r in rows],
            "total": rows[0]["total"] if rows else 0, "skip": skip, "limit": limit,
            "all_total": self.db.scalar("SELECT COUNT(*) FROM dbo.NewsletterSubscriptions") or 0,
        }

    def export_subscribers(self, q=None) -> str:
        sql_where, params = self._where(q)
        out = io.StringIO()
        w = csv.writer(out, lineterminator="\r\n")
        w.writerow(["email", "subscribed_at_utc", "customer_name"])
        for r in self.db.all(
            "SELECT n.email, n.created_at, u.first_name, u.last_name FROM dbo.NewsletterSubscriptions n "
            f"LEFT JOIN dbo.Users u ON u.email = n.email {sql_where} ORDER BY n.created_at, n.id", *params):
            name = f"{r['first_name'] or ''} {r['last_name'] or ''}".strip()
            w.writerow([_safe_cell(r["email"]), r["created_at"].strftime("%Y-%m-%d %H:%M:%S"), _safe_cell(name)])
        return "﻿" + out.getvalue()

    def delete_subscriber(self, subscription_id: int) -> None:
        with self.db.transaction():
            email = self.db.scalar("SELECT email FROM dbo.NewsletterSubscriptions WHERE id = ?", subscription_id)
            if email is None:
                raise ApiError(404, "That subscriber isn't on the list.")
            self.db.execute("DELETE FROM dbo.NewsletterSubscriptions WHERE id = ?", subscription_id)
