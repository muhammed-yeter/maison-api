from flask import current_app
from decimal import Decimal

from extensions import log

from libs.ResponseLib import ApiError

ZERO = Decimal("0.00")


class SiteSettingsModel:
    def __init__(self):
        self.db = current_app.db

    def get_row(self) -> dict:
        r = self.db.one(
            "SELECT store_name, currency, free_shipping_from, shipping_standard, shipping_express, returns_days, low_stock_at "
            "FROM dbo.StoreSettings WHERE id = 1"
        )
        if r is None:
            log.error("dbo.StoreSettings has no row. Run schema.sql again, or insert the row it creates.")
            raise ApiError(503, "The shop isn't fully set up yet. Please try again later.")
        return r

    def get_settings(self) -> dict:
        r = self.get_row()
        return {
            "store_name": r["store_name"],
            "currency": r["currency"].strip(),
            "free_shipping_from": r["free_shipping_from"],
            "shipping": {"standard": r["shipping_standard"], "express": r["shipping_express"]},
            "returns_days": r["returns_days"],
            "low_stock_at": r["low_stock_at"],
        }

    def get_shipping_price(self, settings: dict, delivery: str, subtotal: Decimal) -> Decimal:
        if delivery == "express":
            return Decimal(settings["shipping"]["express"])
        if subtotal >= Decimal(settings["free_shipping_from"]):
            return ZERO
        return Decimal(settings["shipping"]["standard"])
