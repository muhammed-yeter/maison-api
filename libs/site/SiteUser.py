from flask import current_app
from werkzeug.security import check_password_hash, generate_password_hash


USER_COLUMNS = ("id, email, first_name, last_name, phone, size_letter, size_waist, role, created_at, "
                "CAST(CASE WHEN EXISTS (SELECT 1 FROM dbo.NewsletterSubscriptions n WHERE n.email = dbo.Users.email) THEN 1 ELSE 0 END AS BIT) AS newsletter")

_DUMMY_HASH = generate_password_hash("not-a-real-password", method="scrypt")


def to_dto(row: dict) -> dict:
    sizes = {}
    if row.get("size_letter"):
        sizes["letter"] = row["size_letter"]
    if row.get("size_waist"):
        sizes["waist"] = row["size_waist"]
    return {
        "id": row["id"],
        "email": row["email"],
        "first_name": row["first_name"],
        "last_name": row["last_name"],
        "phone": row["phone"] or "",
        "role": row["role"],
        "created_at": row["created_at"],
        "preferences": {"newsletter": bool(row["newsletter"]), "sizes": sizes},
    }


class SiteUser:
    def __init__(self):
        self.db = current_app.db

    def get_user(self, user_id: int):
        return self.db.one(f"SELECT {USER_COLUMNS} FROM dbo.Users WHERE id = ?", user_id)

    def is_email_taken(self, email: str) -> bool:
        return self.db.scalar("SELECT 1 FROM dbo.Users WHERE email = ?", email) is not None

    def create_user(self, first: str, last: str, email: str, password: str) -> int:
        return self.db.scalar(
            "INSERT INTO dbo.Users (email, password_hash, first_name, last_name) "
            "OUTPUT INSERTED.id VALUES (?, ?, ?, ?)",
            email, generate_password_hash(password, method="scrypt"), first, last,
        )

    def check_password(self, email: str, password: str):
        row = self.db.one("SELECT id AS user_id, password_hash FROM dbo.Users WHERE email = ?", email)
        stored = row["password_hash"] if row else _DUMMY_HASH
        matches = check_password_hash(stored, password)
        return row["user_id"] if row and matches else None

    def is_blocked(self, user_id: int) -> bool:
        return bool(self.db.scalar("SELECT is_blocked FROM dbo.Users WHERE id = ?", user_id))

    def claim_guest_orders(self, user_id: int, email: str) -> None:
        self.db.execute("UPDATE dbo.Orders SET user_id = ? WHERE user_id IS NULL AND email = ?", user_id, email)

    def update_profile(self, user_id: int, first: str, last: str, phone: str) -> None:
        self.db.execute(
            "UPDATE dbo.Users SET first_name = ?, last_name = ?, phone = ?, updated_at = SYSUTCDATETIME() WHERE id = ?",
            first, last, phone, user_id,
        )

    def update_preferences(self, user_id: int, letter: str | None, waist: str | None) -> None:
        self.db.execute(
            "UPDATE dbo.Users SET size_letter = ?, size_waist = ?, updated_at = SYSUTCDATETIME() WHERE id = ?",
            letter, waist, user_id,
        )
