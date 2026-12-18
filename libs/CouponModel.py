import re
from datetime import date

from flask import current_app

from libs.ResponseLib import ApiError
from libs.site.SiteCouponModel import normalise
from utils.admin_util import Fields
from utils.validation_util import text


CODE_RE = re.compile(r"^[A-Z0-9_-]{3,30}$")


PROMO_NOT_FOUND = "That promo code doesn't exist."


def _promo_dto(r: dict) -> dict:
    today = r["today"]
    if not r["is_active"]:
        state = "off"
    elif r["starts_on"] and today < r["starts_on"]:
        state = "scheduled"
    elif r["ends_on"] and today > r["ends_on"]:
        state = "ended"
    elif r["max_uses"] is not None and r["used_count"] >= r["max_uses"]:
        state = "used-up"
    else:
        state = "live"
    return {"id": r["id"], "code": r["code"], "description": r["description"], "kind": r["kind"],
            "value": r["value"], "min_subtotal": r["min_subtotal"], "starts_on": r["starts_on"], "ends_on": r["ends_on"],
            "max_uses": r["max_uses"], "used_count": r["used_count"], "once_per_customer": bool(r["once_per_customer"]),
            "is_active": bool(r["is_active"]), "created_at": r["created_at"], "state": state,
            "order_count": r["used_count"], "discount_given": r["discount_given"]}


PROMO_SELECT = (
    "SELECT c.*, u.used_count, u.discount_given, CAST(SYSUTCDATETIME() AS DATE) AS today "
    "FROM dbo.PromoCodes c JOIN dbo.PromoCodeUses u ON u.promo_code_id = c.id ")


def _day(f: Fields, key: str):
    raw = text(f.src.get(key))
    if not raw:
        return None
    try:
        return date.fromisoformat(raw[:10])
    except ValueError:
        f.fail(key, "Use a date such as 2026-12-31.")
        return None


class CouponModel:
    def __init__(self):
        self.db = current_app.db

    def get_coupons(self) -> list[dict]:
        return [_promo_dto(r) for r in self.db.all(PROMO_SELECT + "ORDER BY c.is_active DESC, c.created_at DESC, c.id DESC")]

    def get_coupon(self, promo_id: int):
        r = self.db.one(PROMO_SELECT + "WHERE c.id = ?", promo_id)
        return _promo_dto(r) if r else None

    def parse_coupon(self, b: dict) -> dict:
        f = Fields(b)
        code = normalise(b.get("code"))
        if not code:
            f.fail("code", "Required.")
        elif not CODE_RE.match(code):
            f.fail("code", "Use 3 to 30 letters, numbers, - or _.")
        kind = text(b.get("kind")).lower()
        if kind not in ("percent", "fixed"):
            f.fail("kind", "Choose percent or a fixed amount.")
        value = f.money("value", required=True)
        if value is not None:
            if value <= 0:
                f.fail("value", "Enter more than 0.")
            elif kind == "percent" and value > 100:
                f.fail("value", "A percentage can't be more than 100.")
        d = {"code": code, "kind": kind, "value": value, "description": f.text("description", 160),
             "min_subtotal": f.money("min_subtotal") or 0, "starts_on": _day(f, "starts_on"), "ends_on": _day(f, "ends_on"),
             "max_uses": f.integer("max_uses", 1, 1_000_000), "once_per_customer": f.boolean("once_per_customer", False),
             "is_active": f.boolean("is_active", True)}
        if d["starts_on"] and d["ends_on"] and d["ends_on"] < d["starts_on"]:
            f.fail("ends_on", "The end date can't be before the start date.")
        f.check()
        return d

    def create_coupon(self, d: dict) -> dict:
        return self._save_coupon(d)

    def update_coupon(self, promo_id: int, d: dict) -> dict:
        return self._save_coupon(d, promo_id)

    def _save_coupon(self, d: dict, promo_id: int | None = None) -> dict:
        values = (d["code"], d["description"], d["kind"], d["value"], d["min_subtotal"], d["starts_on"], d["ends_on"],
                  d["max_uses"], 1 if d["once_per_customer"] else 0, 1 if d["is_active"] else 0)
        with self.db.transaction():
            taken = self.db.scalar("SELECT id AS promo_code_id FROM dbo.PromoCodes WITH (UPDLOCK, HOLDLOCK) WHERE code = ?", d["code"])
            if taken is not None and taken != promo_id:
                raise ApiError(409, "Another promo code already uses this code.", {"code": "Already in use."})
            if promo_id is None:
                promo_id = self.db.scalar(
                    "INSERT INTO dbo.PromoCodes (code, description, kind, value, min_subtotal, starts_on, ends_on, max_uses, "
                    "once_per_customer, is_active) OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", *values)
            else:
                old = self.db.one("SELECT code FROM dbo.PromoCodes WITH (UPDLOCK) WHERE id = ?", promo_id)
                if not old:
                    raise ApiError(404, PROMO_NOT_FOUND)
                if old["code"] != d["code"] and self.db.scalar("SELECT TOP 1 1 FROM dbo.Orders WHERE promo_code = ?", old["code"]):
                    raise ApiError(409, "This code has been used, so its name can't change. Switch it off and add a new one.",
                                   {"code": "Already used in orders."})
                self.db.execute(
                    "UPDATE dbo.PromoCodes SET code = ?, description = ?, kind = ?, value = ?, min_subtotal = ?, starts_on = ?, "
                    "ends_on = ?, max_uses = ?, once_per_customer = ?, is_active = ? WHERE id = ?", *values, promo_id)
        return self.get_coupon(promo_id)

    def toggle_coupon(self, promo_id: int, on: bool) -> dict:
        with self.db.transaction():
            if self.db.execute("UPDATE dbo.PromoCodes SET is_active = ? WHERE id = ?", 1 if on else 0, promo_id) != 1:
                raise ApiError(404, PROMO_NOT_FOUND)
        return self.get_coupon(promo_id)

    def delete_coupon(self, promo_id: int) -> None:
        with self.db.transaction():
            r = self.db.one("SELECT code FROM dbo.PromoCodes WITH (UPDLOCK) WHERE id = ?", promo_id)
            if not r:
                raise ApiError(404, PROMO_NOT_FOUND)
            if self.db.scalar("SELECT TOP 1 1 FROM dbo.Orders WHERE promo_code = ?", r["code"]):
                raise ApiError(409, "Orders have used this code, so it stays for their records. Switch it off instead.")
            self.db.execute("DELETE FROM dbo.PromoCodes WHERE id = ?", promo_id)
