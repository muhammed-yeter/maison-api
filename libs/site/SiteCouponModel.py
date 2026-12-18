from flask import current_app
from decimal import ROUND_HALF_UP, Decimal
from libs.ResponseLib import ApiError

CENTS = Decimal("0.01")
NOT_VALID = "That code isn't valid."


def normalise(code) -> str:
    return "".join(str(code or "").split()).upper()[:30]


def discount_for(promo: dict, subtotal: Decimal) -> Decimal:
    value = Decimal(promo["value"])
    if promo["kind"] == "percent":
        amount = (subtotal * value / Decimal(100)).quantize(CENTS, rounding=ROUND_HALF_UP)
    else:
        amount = value
    return min(amount, subtotal).quantize(CENTS)


def _fail(message: str):
    raise ApiError(400, message, {"promo_code": message})


class SiteCouponModel:
    def __init__(self):
        self.db = current_app.db

    def apply_coupon(self, code: str, subtotal: Decimal, currency: str, user_id: int | None, email: str | None,
              lock: bool = False) -> dict:
        code = normalise(code)
        if not code:
            _fail("Enter a code.")
        hint = "WITH (UPDLOCK, ROWLOCK)" if lock else ""
        promo = self.db.one(
            f"SELECT c.id AS promo_code_id, c.code, c.description, c.kind, c.value, c.min_subtotal, c.starts_on, c.ends_on, c.max_uses, "
            f"  (SELECT COUNT(*) FROM dbo.Orders o WHERE o.promo_code = c.code AND o.status <> N'cancelled') AS used_count, "
            f"  c.once_per_customer, c.is_active, CAST(SYSUTCDATETIME() AS DATE) AS today "
            f"FROM dbo.PromoCodes c {hint} WHERE c.code = ?", code)
        if not promo or not promo["is_active"]:
            _fail(NOT_VALID)
        today = promo["today"]
        if promo["starts_on"] and today < promo["starts_on"]:
            _fail(f"That code starts on {promo['starts_on'].strftime('%d %B %Y').lstrip('0')}.")
        if promo["ends_on"] and today > promo["ends_on"]:
            _fail("That code has ended.")
        if promo["max_uses"] is not None and promo["used_count"] >= promo["max_uses"]:
            _fail("That code has been used up.")
        minimum = Decimal(promo["min_subtotal"])
        if subtotal < minimum:
            _fail(f"Spend {minimum:.2f} {currency} or more to use this code.")
        if promo["once_per_customer"] and (user_id is not None or email):
            used = self.db.scalar(
                "SELECT TOP 1 1 FROM dbo.Orders WHERE promo_code = ? AND status <> N'cancelled' "
                "AND (user_id = ? OR email = ?)", promo["code"], user_id, email or "")
            if used:
                _fail("You've already used this code.")
        return {"row": promo, "discount": discount_for(promo, subtotal)}

    def to_dto(self, promo: dict, discount: Decimal) -> dict:
        return {"code": promo["code"], "description": promo["description"], "kind": promo["kind"],
                "value": promo["value"], "discount": discount}
