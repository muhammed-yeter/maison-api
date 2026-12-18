from flask import current_app
from database import db
from libs.ResponseLib import ApiError
from utils.validation_util import require_email, text

STATUSES = ("open", "answered", "closed")
NOT_FOUND = "We couldn't find that message."
PER_HOUR = 5
MAX_MESSAGE = 4000


ACTIVITY = "JOIN dbo.ContactFormActivity a ON a.contact_form_id = f.id "


def form_dto(r: dict) -> dict:
    return {
        "id": r["id"], "subject": r["subject"], "name": r["name"], "email": r["email"],
        "user_id": r["user_id"], "status": r["status"], "created_at": r["created_at"],
        "updated_at": r["updated_at"], "last_message_at": r["last_message_at"],
    }


def thread(form_id: int, user_id: int | None = None):
    where, params = "f.id = ?", [form_id]
    if user_id is not None:
        where += " AND f.user_id = ?"
        params.append(user_id)
    r = db.one(f"SELECT f.*, a.last_message_at FROM dbo.ContactForms f {ACTIVITY} WHERE {where}", *params)
    if not r:
        return None
    out = form_dto(r)
    out["messages"] = [{
        "id": 0, "from_staff": False, "author_name": r["name"], "body": r["message"], "created_at": r["created_at"],
    }] + [{
        "id": m["id"], "from_staff": bool(m["is_staff"]), "author_name": m["author_name"],
        "body": m["message"], "created_at": m["created_at"],
    } for m in db.all("SELECT * FROM dbo.ContactFormReplies WHERE contact_form_id = ? ORDER BY id", form_id)]
    return out


def clean_message(value, field: str = "message") -> str:
    message = text(value)
    if len(message) < 10:
        raise ApiError(400, "Write a message of at least 10 characters.", {field: "At least 10 characters."})
    if len(message) > MAX_MESSAGE:
        raise ApiError(400, f"Keep the message to {MAX_MESSAGE} characters or fewer.",
                       {field: f"{MAX_MESSAGE} characters at most."})
    return message


class SiteContactModel:
    def __init__(self):
        self.db = current_app.db

    def create_message(self, b: dict, user_id: int | None) -> dict:
        errors = {}
        name = text(b.get("name"), 120)
        if not name:
            errors["name"] = "Enter your name."
        subject = text(b.get("subject") or b.get("topic"), 160)
        if not subject:
            errors["subject"] = "Pick a topic."
        if errors:
            raise ApiError(400, "Check the highlighted fields.", errors)
        message = clean_message(b.get("message"))
        with self.db.transaction():
            if user_id is not None:
                email = self.db.scalar("SELECT email FROM dbo.Users WHERE id = ?", user_id)
            else:
                email = require_email(b.get("email"))
            sent = self.db.scalar("SELECT COUNT(*) FROM dbo.ContactForms WHERE email = ? "
                             "AND created_at > DATEADD(HOUR, -1, SYSUTCDATETIME())", email)
            if sent >= PER_HOUR:
                raise ApiError(429, "You've sent several messages in the last hour. Please wait a little before sending another.")
            form_id = self.db.scalar(
                "INSERT INTO dbo.ContactForms (user_id, name, email, subject, message) "
                "OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?)", user_id, name, email, subject, message)
        return {"id": form_id, "in_inbox": user_id is not None}

    def get_messages(self, user_id: int) -> list[dict]:
        rows = self.db.all(
            "SELECT f.*, a.last_message_at, (SELECT COUNT(*) FROM dbo.ContactFormReplies r WHERE r.contact_form_id = f.id) AS replies, "
            "  (SELECT TOP 1 r.is_staff FROM dbo.ContactFormReplies r WHERE r.contact_form_id = f.id "
            "   ORDER BY r.id DESC) AS last_staff "
            "FROM dbo.ContactForms f " + ACTIVITY + "WHERE f.user_id = ? ORDER BY a.last_message_at DESC, f.id DESC", user_id)
        out = []
        for r in rows:
            item = form_dto(r)
            item["reply_count"] = r["replies"]
            item["last_from_staff"] = bool(r["last_staff"]) if r["last_staff"] is not None else False
            out.append(item)
        return out

    def reply_message(self, user_id: int, form_id: int, b: dict) -> None:
        message = clean_message(b.get("message"))
        with self.db.transaction():
            f = self.db.one("SELECT f.status, u.first_name, u.last_name FROM dbo.ContactForms f WITH (UPDLOCK) "
                       "JOIN dbo.Users u ON u.id = f.user_id WHERE f.id = ? AND f.user_id = ?", form_id, user_id)
            if not f:
                raise ApiError(404, NOT_FOUND)
            if f["status"] == "closed":
                raise ApiError(409, "This conversation is closed. Send a new message from the Contact us page.")
            self.db.execute("INSERT INTO dbo.ContactFormReplies (contact_form_id, author_user_id, author_name, is_staff, message) "
                       "VALUES (?, ?, ?, 0, ?)", form_id, user_id, f"{f['first_name']} {f['last_name']}".strip()[:170], message)
            self.db.execute("UPDATE dbo.ContactForms SET status = N'open', updated_at = SYSUTCDATETIME() WHERE id = ?",
                       form_id)
