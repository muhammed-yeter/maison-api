from flask import current_app

from libs.ResponseLib import ApiError

GONE = "That address no longer exists."
REQUIRED = ("first_name", "last_name", "address", "city", "postcode", "country")


def to_dto(r: dict) -> dict:
    return {
        "id": r["id"], "label": r["label"], "first_name": r["first_name"], "last_name": r["last_name"],
        "phone": r["phone"], "address": r["address_line"], "city": r["city"], "postcode": r["postcode"],
        "country": r["country"], "is_default": bool(r["is_default"]),
    }


class SiteAddressModel:
    def __init__(self):
        self.db = current_app.db

    def get_addresses(self, user_id: int) -> list[dict]:
        return [to_dto(r) for r in self.db.all(
            "SELECT * FROM dbo.UserAddresses WHERE user_id = ? ORDER BY id", user_id,
        )]

    def _owned(self, user_id: int, address_id: int):
        return self.db.one(
            "SELECT id AS address_id, is_default FROM dbo.UserAddresses WITH (UPDLOCK) WHERE id = ? AND user_id = ?",
            address_id, user_id,
        )

    def _clear_default(self, user_id: int) -> None:
        self.db.execute("UPDATE dbo.UserAddresses SET is_default = 0 WHERE user_id = ? AND is_default = 1", user_id)

    def save_address(self, user_id: int, data: dict, address_id: int | None = None) -> bool:
        existing = self._owned(user_id, address_id) if address_id is not None else None
        if address_id is not None and not existing:
            raise ApiError(404, GONE)
        count = self.db.scalar("SELECT COUNT(*) FROM dbo.UserAddresses WITH (UPDLOCK, HOLDLOCK) WHERE user_id = ?", user_id)
        is_default = bool(data.get("is_default")) or count == 0 or bool(existing and existing["is_default"])
        if is_default:
            self._clear_default(user_id)
        values = (data["label"] or data["city"], data["first_name"], data["last_name"], data["phone"],
                  data["address"], data["city"], data["postcode"], data["country"], 1 if is_default else 0)
        if existing:
            self.db.execute(
                "UPDATE dbo.UserAddresses SET label = ?, first_name = ?, last_name = ?, phone = ?, address_line = ?, "
                "city = ?, postcode = ?, country = ?, is_default = ? WHERE id = ? AND user_id = ?",
                *values, address_id, user_id,
            )
            return False
        self.db.execute(
            "INSERT INTO dbo.UserAddresses (label, first_name, last_name, phone, address_line, city, postcode, country, is_default, user_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            *values, user_id,
        )
        return True

    def delete_address(self, user_id: int, address_id: int) -> None:
        with self.db.transaction():
            row = self._owned(user_id, address_id)
            if not row:
                raise ApiError(404, GONE)
            self.db.execute("DELETE FROM dbo.UserAddresses WHERE id = ?", address_id)
            if row["is_default"]:
                self.db.execute(
                    "UPDATE dbo.UserAddresses SET is_default = 1 WHERE id = "
                    "(SELECT TOP 1 id AS address_id FROM dbo.UserAddresses WHERE user_id = ? ORDER BY id)",
                    user_id,
                )

    def set_default_address(self, user_id: int, address_id: int) -> None:
        with self.db.transaction():
            if not self._owned(user_id, address_id):
                raise ApiError(404, GONE)
            self._clear_default(user_id)
            self.db.execute("UPDATE dbo.UserAddresses SET is_default = 1 WHERE id = ?", address_id)

    def has_same(self, user_id: int, address: str, postcode: str, last_name: str) -> bool:
        return self.db.scalar(
            "SELECT 1 FROM dbo.UserAddresses WHERE user_id = ? AND address_line = ? AND postcode = ? AND last_name = ?",
            user_id, address, postcode, last_name,
        ) is not None
