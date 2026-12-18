from flask import current_app

from libs.NotificationLib import ticket_reply
from libs.ResponseLib import ApiError
from utils.admin_util import like
from libs.site.SiteContactModel import ACTIVITY, NOT_FOUND, STATUSES, clean_message, form_dto

SORTS = {
    "latest": "a.last_message_at DESC, f.id DESC",
    "oldest": "a.last_message_at ASC, f.id ASC",
    "newest-first-message": "f.created_at DESC, f.id DESC",
}


class ContactModel:
    def __init__(self):
        self.db = current_app.db

    def get_counts(self) -> dict:
        out = {s: 0 for s in STATUSES}
        for r in self.db.all("SELECT status, COUNT(*) AS N FROM dbo.ContactForms GROUP BY status"):
            out[r["status"]] = r["N"]
        return out

    def get_contact_forms(self, *, status=None, q=None, who=None, sort=None, skip=0, limit=20) -> dict:
        where, params = [], []
        for word in (q or "").split()[:6]:
            pattern = like(word)
            where.append("(f.subject LIKE ? OR f.name LIKE ? OR f.email LIKE ? OR f.message LIKE ?)")
            params += [pattern] * 4
        if who == "customers":
            where.append("f.user_id IS NOT NULL")
        elif who == "guests":
            where.append("f.user_id IS NULL")
        base = ("WHERE " + " AND ".join(where)) if where else ""
        counts = {s: 0 for s in STATUSES}
        for r in self.db.all(f"SELECT f.status, COUNT(*) AS N FROM dbo.ContactForms f {base} GROUP BY f.status", *params):
            counts[r["status"]] = r["N"]
        if status:
            where.append("f.status = ?")
            params.append(status)
        sql_where = ("WHERE " + " AND ".join(where)) if where else ""
        rows = self.db.all(
            "SELECT f.*, a.last_message_at, LEFT(f.message, 160) AS preview, "
            "  (SELECT COUNT(*) FROM dbo.ContactFormReplies r WHERE r.contact_form_id = f.id) AS replies, "
            "  (SELECT TOP 1 r.is_staff FROM dbo.ContactFormReplies r WHERE r.contact_form_id = f.id "
            "   ORDER BY r.id DESC) AS last_staff, COUNT(*) OVER () AS total "
            f"FROM dbo.ContactForms f {ACTIVITY}{sql_where} ORDER BY {SORTS.get(sort or '', SORTS['latest'])} "
            "OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
            *params, skip, limit)
        items = []
        for r in rows:
            item = form_dto(r)
            item.update({"preview": r["preview"], "reply_count": r["replies"], "is_guest": r["user_id"] is None,
                         "last_from_staff": bool(r["last_staff"]) if r["last_staff"] is not None else False})
            items.append(item)
        return {"items": items, "total": rows[0]["total"] if rows else 0, "skip": skip, "limit": limit,
                "status_counts": counts}

    def reply_contact_form(self, form_id: int, b: dict, admin_id: int, admin_name: str) -> dict:
        message = clean_message(b.get("message"))
        status = (str(b.get("status") or "answered")).strip().lower()
        if status not in ("answered", "closed"):
            raise ApiError(400, "After a reply the status can be answered or closed.", {"status": "Use answered or closed."})
        with self.db.transaction():
            f = self.db.one("SELECT id AS contact_form_id, user_id, subject FROM dbo.ContactForms WITH (UPDLOCK) WHERE id = ?",
                       form_id)
            if not f:
                raise ApiError(404, NOT_FOUND)
            self.db.execute("INSERT INTO dbo.ContactFormReplies (contact_form_id, author_user_id, author_name, is_staff, message) "
                       "VALUES (?, ?, ?, 1, ?)", form_id, admin_id, admin_name[:170], message)
            self.db.execute("UPDATE dbo.ContactForms SET status = ?, updated_at = SYSUTCDATETIME() "
                       "WHERE id = ?", status, form_id)
            notified = f["user_id"] is not None
            if notified:
                ticket_reply(f["user_id"], form_id, f["subject"], message)
        return {"notified": notified}

    def change_status(self, form_id: int, status: str) -> None:
        if status not in STATUSES:
            raise ApiError(400, f"status can be {', '.join(STATUSES)}.", {"status": "Pick a status."})
        with self.db.transaction():
            if self.db.execute("UPDATE dbo.ContactForms SET status = ?, updated_at = SYSUTCDATETIME() WHERE id = ?",
                          status, form_id) != 1:
                raise ApiError(404, NOT_FOUND)

    def delete_contact_form(self, form_id: int) -> None:
        with self.db.transaction():
            if self.db.execute("DELETE FROM dbo.ContactForms WHERE id = ?", form_id) != 1:
                raise ApiError(404, NOT_FOUND)
            self.db.execute("DELETE FROM dbo.Notifications WHERE type = N'ticket_reply' AND link_url = ?",
                       f"/account/inbox/messages/{form_id}")
