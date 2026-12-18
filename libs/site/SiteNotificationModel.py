from flask import current_app

from libs.NotificationLib import TYPES
from libs.ResponseLib import ApiError


def _dto(r: dict) -> dict:
    return {"id": r["id"], "type": r["type"], "title": r["title"], "body": r["body"],
            "link": r["link_url"] or None, "is_read": bool(r["is_read"]), "created_at": r["created_at"]}


class SiteNotificationModel:
    def __init__(self):
        self.db = current_app.db

    def get_unread_count(self, user_id: int) -> int:
        return self.db.scalar("SELECT COUNT(*) FROM dbo.Notifications WHERE user_id = ? AND is_read = 0", user_id) or 0

    def get_notifications(self, user_id: int, *, kind=None, unread_only=False, page=1, page_size=20) -> dict:
        where, params = ["user_id = ?"], [user_id]
        if kind:
            where.append("type = ?")
            params.append(kind)
        if unread_only:
            where.append("is_read = 0")
        rows = self.db.all(
            f"SELECT *, COUNT(*) OVER () AS total FROM dbo.Notifications WHERE {' AND '.join(where)} "
            "ORDER BY id DESC OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
            *params, (page - 1) * page_size, page_size)
        return {"items": [_dto(r) for r in rows], "total": rows[0]["total"] if rows else 0,
                "page": page, "page_size": page_size, "unread_count": self.get_unread_count(user_id)}

    def set_read(self, user_id: int, notification_id: int, is_read: bool) -> dict:
        with self.db.transaction():
            if self.db.execute("UPDATE dbo.Notifications SET is_read = ? WHERE id = ? AND user_id = ?",
                          1 if is_read else 0, notification_id, user_id) != 1:
                raise ApiError(404, "That notification doesn't exist.")
        return _dto(self.db.one("SELECT * FROM dbo.Notifications WHERE id = ?", notification_id))

    def read_all(self, user_id: int, kind=None) -> int:
        with self.db.transaction():
            if kind:
                return self.db.execute("UPDATE dbo.Notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0 AND type = ?",
                                  user_id, kind)
            return self.db.execute("UPDATE dbo.Notifications SET is_read = 1 WHERE user_id = ? AND is_read = 0", user_id)

    def delete_notification(self, user_id: int, notification_id: int) -> None:
        with self.db.transaction():
            if self.db.execute("DELETE FROM dbo.Notifications WHERE id = ? AND user_id = ?",
                          notification_id, user_id) != 1:
                raise ApiError(404, "That notification doesn't exist.")

    def valid_type(self, value) -> str | None:
        value = (value or "").strip().lower()
        if not value:
            return None
        if value not in TYPES:
            raise ApiError(400, f"type can be {', '.join(TYPES)}.")
        return value
