from flask import current_app

from libs.site.SiteSettingsModel import SiteSettingsModel


class StoreSettingsModel:
    def __init__(self):
        self.db = current_app.db

    def get_settings(self) -> dict:
        settings = SiteSettingsModel().get_settings()
        settings["updated_at"] = self.db.scalar("SELECT updated_at FROM dbo.StoreSettings WHERE id = 1")
        return settings

    def update_settings(self, d: dict) -> None:
        values = (d["store_name"], d["currency"], d["free_shipping_from"], d["standard"], d["express"], d["returns_days"],
                  d["low_stock_at"])
        with self.db.transaction():
            changed = self.db.execute(
                "UPDATE dbo.StoreSettings SET store_name = ?, currency = ?, free_shipping_from = ?, shipping_standard = ?, "
                "shipping_express = ?, returns_days = ?, low_stock_at = ?, updated_at = SYSUTCDATETIME() WHERE id = 1", *values)
            if changed == 0:
                self.db.execute("INSERT INTO dbo.StoreSettings (id, store_name, currency, free_shipping_from, "
                           "shipping_standard, shipping_express, returns_days, low_stock_at) VALUES (1, ?, ?, ?, ?, ?, ?, ?)", *values)
