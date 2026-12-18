from flask import current_app
from decimal import Decimal

from utils.price_util import final_price_sql
from extensions import config

from libs.ResponseLib import ApiError
from libs.site.SiteProductModel import SiteProductModel

NOT_IN_BAG = "That item is no longer in your bag."
NOT_FOUND = "We couldn't find that piece."


def check_variant(product_id, colour: str, size: str, lock: bool = False) -> dict:
    if not isinstance(product_id, int) or product_id <= 0:
        raise ApiError(404, NOT_FOUND)
    v = SiteProductModel().find_variant(product_id, colour, size, lock=lock)
    if v is None:
        raise ApiError(404, NOT_FOUND)
    if v["colour_id"] is None:
        raise ApiError(400, f"{v['name']} doesn't come in {colour}.", {"colour": "Not offered."})
    if not v["size_offered"] or v["variant_id"] is None:
        raise ApiError(400, f"{v['name']} doesn't come in size {size}.", {"size": "Not offered."})
    if v["stock"] <= 0:
        raise ApiError(409, f"{v['name']} is sold out in {v['colour']}, size {size}.")
    return v


class SiteBasketModel:
    def __init__(self):
        self.db = current_app.db

    def get_cart_id(self, user_id: int) -> int:
        cid = self.db.scalar("SELECT id AS cart_id FROM dbo.Carts WITH (UPDLOCK, HOLDLOCK) WHERE user_id = ?", user_id)
        if cid is None:
            cid = self.db.scalar("INSERT INTO dbo.Carts (user_id) OUTPUT INSERTED.id VALUES (?)", user_id)
        return cid

    def get_basket(self, user_id: int) -> dict:
        rows = self.db.all(
            "SELECT ci.id AS cart_item_id, pc.product_id, pc.name AS colour, v.size, ci.quantity, "
            "COALESCE(pc.price_override, p.price) AS base_price, "
            f"{final_price_sql('COALESCE(pc.price_override, p.price)')} AS unit_price, "
            "CAST(CASE WHEN v.stock > 0 AND p.is_active = 1 THEN 1 ELSE 0 END AS BIT) AS available "
            "FROM dbo.Carts c "
            "JOIN dbo.CartItems ci ON ci.cart_id = c.id "
            "JOIN dbo.ProductVariants v ON v.id = ci.variant_id "
            "JOIN dbo.ProductColours pc ON pc.id = v.colour_id "
            "JOIN dbo.Products p ON p.id = pc.product_id "
            "WHERE c.user_id = ? ORDER BY ci.id",
            user_id,
        )
        items = []
        for r in rows:
            unit = Decimal(r["unit_price"])
            items.append({
                "cart_item_id": r["cart_item_id"], "product_id": r["product_id"], "colour": r["colour"], "size": r["size"],
                "quantity": r["quantity"], "base_price": r["base_price"], "unit_price": unit, "line_total": (unit * r["quantity"]).quantize(Decimal("0.01")),
                "available": bool(r["available"]),
            })
        return {
            "items": items,
            "item_count": sum(i["quantity"] for i in items),
            "subtotal": sum((i["line_total"] for i in items), Decimal("0.00")),
        }

    def _add(self, cart_id: int, variant: dict, qty: int) -> bool:
        existing = self.db.one(
            "SELECT id AS cart_item_id, quantity FROM dbo.CartItems WITH (UPDLOCK, HOLDLOCK) WHERE cart_id = ? AND variant_id = ?",
            cart_id, variant["variant_id"],
        )
        if existing:
            self.db.execute(
                "UPDATE dbo.CartItems SET quantity = ? WHERE id = ?",
                min(config.MAX_QTY, existing["quantity"] + qty), existing["cart_item_id"],
            )
            return False
        self.db.execute(
            "INSERT INTO dbo.CartItems (cart_id, variant_id, quantity) VALUES (?, ?, ?)",
            cart_id, variant["variant_id"], min(config.MAX_QTY, qty),
        )
        return True

    def add_item(self, user_id: int, product_id, colour: str, size: str, qty: int) -> bool:
        with self.db.transaction():
            variant = check_variant(product_id, colour, size)
            created = self._add(self.get_cart_id(user_id), variant, qty)
            self.db.execute("UPDATE dbo.Carts SET updated_at = SYSUTCDATETIME() WHERE user_id = ?", user_id)
        return created

    def update_item(self, user_id: int, cart_item_id: int, colour: str | None, size: str | None, qty: int | None) -> None:
        with self.db.transaction():
            row = self.db.one(
                "SELECT ci.id AS cart_item_id, ci.cart_id, pc.product_id, ci.variant_id, ci.quantity, pc.name AS colour, v.size "
                "FROM dbo.CartItems ci WITH (UPDLOCK) "
                "JOIN dbo.Carts c ON c.id = ci.cart_id "
                "JOIN dbo.ProductVariants v ON v.id = ci.variant_id "
                "JOIN dbo.ProductColours pc ON pc.id = v.colour_id "
                "WHERE ci.id = ? AND c.user_id = ?",
                cart_item_id, user_id,
            )
            if not row:
                raise ApiError(404, NOT_IN_BAG)
            new_colour = colour if colour is not None else row["colour"]
            new_size = size if size is not None else row["size"]
            variant_id = row["variant_id"]
            if new_colour != row["colour"] or new_size != row["size"]:
                variant_id = check_variant(row["product_id"], new_colour, new_size)["variant_id"]
            quantity = row["quantity"] if qty is None else min(config.MAX_QTY, qty)

            if variant_id != row["variant_id"]:
                twin = self.db.one(
                    "SELECT id AS cart_item_id, quantity FROM dbo.CartItems WITH (UPDLOCK) WHERE cart_id = ? AND variant_id = ? AND id <> ?",
                    row["cart_id"], variant_id, cart_item_id,
                )
                if twin:
                    self.db.execute("DELETE FROM dbo.CartItems WHERE id = ?", twin["cart_item_id"])
                    quantity = min(config.MAX_QTY, quantity + twin["quantity"])
            self.db.execute(
                "UPDATE dbo.CartItems SET variant_id = ?, quantity = ? WHERE id = ?",
                variant_id, quantity, cart_item_id,
            )
            self.db.execute("UPDATE dbo.Carts SET updated_at = SYSUTCDATETIME() WHERE id = ?", row["cart_id"])

    def remove_item(self, user_id: int, cart_item_id: int) -> None:
        with self.db.transaction():
            changed = self.db.execute(
                "DELETE ci FROM dbo.CartItems ci JOIN dbo.Carts c ON c.id = ci.cart_id "
                "WHERE ci.id = ? AND c.user_id = ?",
                cart_item_id, user_id,
            )
            if changed == 0:
                raise ApiError(404, NOT_IN_BAG)

    def clear_basket(self, user_id: int) -> None:
        self.db.execute(
            "DELETE ci FROM dbo.CartItems ci JOIN dbo.Carts c ON c.id = ci.cart_id WHERE c.user_id = ?",
            user_id,
        )

    def merge_basket(self, user_id: int, items: list) -> None:
        with self.db.transaction():
            cart_id = self.get_cart_id(user_id)
            for item in items[:100]:
                if not isinstance(item, dict):
                    continue
                try:
                    product_id = int(item.get("product_id"))
                    qty = int(item.get("quantity", 1))
                    variant = check_variant(product_id, str(item.get("colour", "")), str(item.get("size", "")))
                except (ApiError, TypeError, ValueError):
                    continue
                if qty >= 1:
                    self._add(cart_id, variant, qty)
