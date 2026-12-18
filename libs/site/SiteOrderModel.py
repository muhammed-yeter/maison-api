from flask import current_app
import secrets
import string
from collections import defaultdict
from decimal import Decimal

from extensions import config

from libs.ResponseLib import ApiError
from libs.site.SiteAddressModel import SiteAddressModel
from libs.site.SiteBasketModel import SiteBasketModel, check_variant
from libs.site.SiteCouponModel import SiteCouponModel
from libs.site.SiteSettingsModel import SiteSettingsModel

ALPHABET = string.ascii_uppercase + string.digits
BLOCKED = "This account can't place orders. Contact us if you think this is a mistake."
CENTS = Decimal("0.01")


def _order_number() -> str:
    return "MS-" + "".join(secrets.choice(ALPHABET) for _ in range(7))


def _to_dto(o: dict, lines: list[dict], history: list[dict] | None = None) -> dict:
    return {
        "id": o["id"], "number": o["order_number"], "placed_at": o["placed_at"], "user_id": o["user_id"],
        "email": o["email"],
        "lines": [{
            "product_id": l["product_id"], "name": l["product_name"], "colour": l["colour"],
            "size": l["size"], "quantity": l["quantity"], "unit_price": l["unit_price"], "line_total": l["line_total"],
            "image": l["image_url"], "image_fit_to_box": bool(l["image_fit_to_box"]), "sku": l["sku"], "variant_id": l["variant_id"],
        } for l in lines],
        "subtotal": o["subtotal"], "discount": o["discount"], "promo_code": o["promo_code"],
        "shipping": o["shipping"], "total": o["total"],
        "can_cancel": o["status"] == "pending",
        "currency": (o["currency"] or "").strip(),
        "delivery": o["delivery"], "status": o["status"], "status_changed_at": o["status_changed_at"],
        "history": [{"status": h["status"], "note": h["note"], "changed_at": h["changed_at"]} for h in (history or [])],
        "ship_to": {
            "first_name": o["ship_first_name"], "last_name": o["ship_last_name"], "email": o["email"],
            "phone": o["ship_phone"], "address": o["ship_address"], "city": o["ship_city"],
            "postcode": o["ship_postcode"], "country": o["ship_country"],
        },
    }


class SiteOrderModel:
    def __init__(self):
        self.db = current_app.db

    def _load(self, where: str, *params) -> list[dict]:
        orders = self.db.all(f"SELECT * FROM dbo.OrdersWithTotals WHERE {where} ORDER BY placed_at DESC, id DESC", *params)
        if not orders:
            return []
        id_list = ",".join(str(o["id"]) for o in orders)
        lines = defaultdict(list)
        for l in self.db.all(
            "SELECT * FROM dbo.OrderItems WHERE order_id IN (SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ',')) "
            "ORDER BY order_id, sort_order", id_list,
        ):
            lines[l["order_id"]].append(l)
        history = defaultdict(list)
        for h in self.db.all(
            "SELECT order_id, status, note, changed_at FROM dbo.OrderStatusHistory "
            "WHERE order_id IN (SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ',')) ORDER BY order_id, id", id_list,
        ):
            history[h["order_id"]].append(h)
        return [_to_dto(o, lines[o["id"]], history[o["id"]]) for o in orders]

    def get_orders(self, user_id: int) -> list[dict]:
        return self._load("user_id = ?", user_id)

    def get_order(self, user_id: int, number: str):
        found = self._load("user_id = ? AND order_number = ?", user_id, number)
        return found[0] if found else None

    def create_order(self, user_id: int | None, email: str, delivery: str, ship: dict, items: list[dict], save_address: bool,
              promo_code: str = "") -> dict:
        with self.db.transaction():
            if self.db.scalar("SELECT 1 FROM dbo.Users WHERE email = ? AND is_blocked = 1", email):
                raise ApiError(403, BLOCKED)
            lines = []
            wanted = defaultdict(int)
            for i in items:
                v = check_variant(i["product_id"], i["colour"], i["size"], lock=True)
                qty = max(1, min(config.MAX_QTY, i["quantity"]))
                wanted[v["variant_id"]] += qty
                if wanted[v["variant_id"]] > v["stock"]:
                    raise ApiError(409, f"Only {v['stock']} left of {v['name']} in {v['colour']}, size {v['size']}.")
                unit = Decimal(v["unit_price"]).quantize(CENTS)
                lines.append({"v": v, "qty": qty, "unit": unit, "total": (unit * qty).quantize(CENTS)})

            subtotal = sum((l["total"] for l in lines), Decimal("0.00"))
            settings = SiteSettingsModel().get_settings()
            promo, discount = None, Decimal("0.00")
            if promo_code:
                applied = SiteCouponModel().apply_coupon(promo_code, subtotal, settings["currency"], user_id, email, lock=True)
                promo, discount = applied["row"], applied["discount"]
            shipping = SiteSettingsModel().get_shipping_price(settings, delivery, subtotal - discount).quantize(CENTS)

            for variant_id, qty in wanted.items():
                if self.db.execute("UPDATE dbo.ProductVariants SET stock = stock - ? WHERE id = ? AND stock >= ?",
                              qty, variant_id, qty) != 1:
                    raise ApiError(409, "Some pieces in your bag have just sold out. Check your bag and try again.")

            number = _order_number()
            while self.db.scalar("SELECT 1 FROM dbo.Orders WHERE order_number = ?", number):
                number = _order_number()
            order_id = self.db.scalar(
                "INSERT INTO dbo.Orders (order_number, user_id, email, delivery, discount, promo_code, shipping, "
                "currency, ship_first_name, ship_last_name, ship_phone, ship_address, ship_city, ship_postcode, ship_country) "
                "OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                number, user_id, email, delivery, discount, promo["code"] if promo else None, shipping,
                settings["currency"],
                ship["first_name"], ship["last_name"], ship["phone"], ship["address"], ship["city"],
                ship["postcode"], ship["country"],
            )
            self.db.execute("INSERT INTO dbo.OrderStatusHistory (order_id, status, note) VALUES (?, N'pending', N'Order placed')",
                       order_id)
            for n, l in enumerate(lines):
                v = l["v"]
                self.db.execute(
                    "INSERT INTO dbo.OrderItems (order_id, product_id, variant_id, product_name, colour, size, sku, "
                    "image_url, image_fit_to_box, quantity, unit_price, sort_order) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    order_id, v["product_id"], v["variant_id"], v["name"], v["colour"], v["size"],
                    v["sku"], v["image"] or "", 1 if v["image_fit_to_box"] else 0, l["qty"], l["unit"], n,
                )

            if user_id is not None:
                SiteBasketModel().clear_basket(user_id)
                if save_address and not SiteAddressModel().has_same(user_id, ship["address"], ship["postcode"], ship["last_name"]):
                    SiteAddressModel().save_address(user_id, {**ship, "label": ship["city"], "is_default": False})

            placed = self._load("id = ?", order_id)[0]
        return placed

    def restock_items(self, order_id: int) -> None:
        self.db.execute(
            "UPDATE v SET stock = v.stock + i.qty FROM dbo.ProductVariants v "
            "JOIN (SELECT variant_id, SUM(quantity) AS qty FROM dbo.OrderItems "
            "      WHERE order_id = ? AND variant_id IS NOT NULL GROUP BY variant_id) i ON i.variant_id = v.id",
            order_id)

    def cancel_order(self, user_id: int, number: str) -> dict:
        with self.db.transaction():
            o = self.db.one("SELECT id AS order_id, status, promo_code FROM dbo.Orders WITH (UPDLOCK, ROWLOCK) "
                       "WHERE order_number = ? AND user_id = ?", number, user_id)
            if not o:
                raise ApiError(404, "We couldn't find that order on your account.")
            if o["status"] == "cancelled":
                raise ApiError(409, "This order is already cancelled.")
            if o["status"] != "pending":
                raise ApiError(409, "We've already started on this order, so it can't be cancelled here. "
                                    "Contact us and we'll do our best.")
            name = self.db.one("SELECT first_name, last_name FROM dbo.Users WHERE id = ?", user_id)
            self.restock_items(o["order_id"])
            self.db.execute("UPDATE dbo.Orders SET status = N'cancelled' WHERE id = ?", o["order_id"])
            who = f"{name['first_name']} {name['last_name']}".strip()[:155] + " (customer)"
            self.db.execute("INSERT INTO dbo.OrderStatusHistory (order_id, status, note, changed_by_user_id, changed_by_name) "
                       "VALUES (?, N'cancelled', N'Cancelled by you', ?, ?)", o["order_id"], user_id, who)
            return self._load("id = ?", o["order_id"])[0]
