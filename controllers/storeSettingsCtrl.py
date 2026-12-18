import re

from flask import Blueprint

from libs.AuthLib import admin_required
from libs.ResponseLib import success_response
from libs.StoreSettingsModel import StoreSettingsModel
from utils.admin_util import Fields
from utils.validation_util import body

store_settings = Blueprint('store_settings', __name__, url_prefix='/settings')


@store_settings.get('/get_settings')
@admin_required
def get_settings():
    return success_response(StoreSettingsModel().get_settings())


@store_settings.post('/update')
@admin_required
def update_store_settings():
    b = body()
    f = Fields(b)
    shipping = b.get("shipping") if isinstance(b.get("shipping"), dict) else {}
    sf = Fields(shipping)
    d = {
        "store_name": f.text("store_name", 80, required=True),
        "currency": f.text("currency", 3, required=True).upper(),
        "free_shipping_from": f.money("free_shipping_from", required=True),
        "standard": sf.money("standard", required=True),
        "express": sf.money("express", required=True),
        "returns_days": f.integer("returns_days", 0, 365, required=True),
        "low_stock_at": f.integer("low_stock_at", 0, 100),
    }
    if d["currency"] and not re.fullmatch(r"[A-Z]{3}", d["currency"]):
        f.fail("currency", "Use a three-letter code such as USD, EUR or TRY.")
    for k, v in sf.errors.items():
        f.fail(f"shipping.{k}", v)
    f.check()
    if d["low_stock_at"] is None:
        d["low_stock_at"] = StoreSettingsModel().get_settings()["low_stock_at"]
    ssm = StoreSettingsModel()
    ssm.update_settings(d)
    return success_response(ssm.get_settings(), message="Settings saved.")
