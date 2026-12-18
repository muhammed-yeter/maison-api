from flask import Blueprint, request

from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteOrderModel import SiteOrderModel
from utils.validation_util import body, require_email, text, to_int

site_order = Blueprint('site_order', __name__, url_prefix='/site/order')

SHIP_FIELDS = {"first_name": 80, "last_name": 80, "phone": 40, "address": 300, "city": 120, "postcode": 20, "country": 80}
SHIP_REQUIRED = ("first_name", "last_name", "address", "city", "postcode", "country")
ORDER_MISSING = "We couldn't find that order on your account."


def order_number(value) -> str:
    number = text(value, 16).upper()
    if not number:
        raise ApiError(404, ORDER_MISSING, {"order_number": "Required."})
    return number


@site_order.post('/create')
@jwt_required(optional=True)
def create_site_order():
    post = body()
    raw_items = post.get("items") if isinstance(post.get("items"), list) else []
    if not raw_items:
        raise ApiError(400, "Your bag is empty.")
    raw_ship = post.get("ship_to") if isinstance(post.get("ship_to"), dict) else {}
    email = require_email(post.get("email") or raw_ship.get("email"))
    ship = {k: text(raw_ship.get(k), n) for k, n in SHIP_FIELDS.items()}
    for k in SHIP_REQUIRED:
        if not ship[k]:
            raise ApiError(400, "Fill in every required delivery field.", {k: "Required."})
    items = []
    for i in raw_items[:50]:
        if not isinstance(i, dict):
            raise ApiError(400, "Your bag has an item we can't read.")
        product_id = to_int(i.get("product_id"))
        if product_id is None:
            raise ApiError(404, "We couldn't find that piece.")
        qty = to_int(i.get("quantity"))
        if qty is None or qty < 1:
            raise ApiError(400, "Quantity must be at least 1.", {"quantity": "At least 1."})
        items.append({"product_id": product_id, "colour": text(i.get("colour"), 60), "size": text(i.get("size"), 20), "quantity": qty})
    user_id = get_jwt_identity()
    delivery = "express" if post.get("delivery") == "express" else "standard"
    som = SiteOrderModel()
    result = som.create_order(user_id, email, delivery, ship, items, bool(post.get("save_address")) and user_id is not None,
                              text(post.get("promo_code"), 40))
    return success_response(result, 201)


@site_order.get('/get_orders')
@jwt_required()
def get_orders():
    return success_response(SiteOrderModel().get_orders(get_jwt_identity()))


@site_order.get('/get_order')
@jwt_required()
def get_order():
    result = SiteOrderModel().get_order(get_jwt_identity(), order_number(request.args.get("order_number")))
    if not result:
        raise ApiError(404, ORDER_MISSING)
    return success_response(result)


@site_order.post('/cancel')
@jwt_required()
def cancel_order():
    result = SiteOrderModel().cancel_order(get_jwt_identity(), order_number(body().get("order_number")))
    return success_response(result, message="Your order is cancelled.")
