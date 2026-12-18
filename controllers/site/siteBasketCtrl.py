from flask import Blueprint

from database import db
from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteBasketModel import NOT_FOUND, NOT_IN_BAG, SiteBasketModel
from utils.validation_util import body, require_int, text, to_int

site_basket = Blueprint('site_basket', __name__, url_prefix='/site/basket')


def read_quantity(value, message="Quantity must be at least 1."):
    qty = to_int(value)
    if qty is None or qty < 1:
        raise ApiError(400, message, {"quantity": "At least 1."})
    return qty


@site_basket.get('/get_basket')
@jwt_required()
def get_basket():
    return success_response(SiteBasketModel().get_basket(get_jwt_identity()))


@site_basket.post('/add_item')
@jwt_required()
def add_item():
    post = body()
    product_id = require_int(post.get("product_id"), "product_id", NOT_FOUND, 404)
    qty = read_quantity(post.get("quantity", 1))
    user_id = get_jwt_identity()
    sbm = SiteBasketModel()
    created = sbm.add_item(user_id, product_id, text(post.get("colour"), 60), text(post.get("size"), 20), qty)
    return success_response(sbm.get_basket(user_id), 201 if created else 200)


@site_basket.post('/update_item')
@jwt_required()
def update_item():
    post = body()
    cart_item_id = require_int(post.get("cart_item_id"), "cart_item_id", NOT_IN_BAG, 404)
    qty = None
    if post.get("quantity") is not None:
        qty = read_quantity(post.get("quantity"), "Quantity must be at least 1. Remove the item instead.")
    colour = text(post.get("colour"), 60) if post.get("colour") is not None else None
    size = text(post.get("size"), 20) if post.get("size") is not None else None
    user_id = get_jwt_identity()
    sbm = SiteBasketModel()
    sbm.update_item(user_id, cart_item_id, colour, size, qty)
    return success_response(sbm.get_basket(user_id))


@site_basket.post('/remove_item')
@jwt_required()
def remove_item():
    cart_item_id = require_int(body().get("cart_item_id"), "cart_item_id", NOT_IN_BAG, 404)
    user_id = get_jwt_identity()
    sbm = SiteBasketModel()
    sbm.remove_item(user_id, cart_item_id)
    return success_response(sbm.get_basket(user_id))


@site_basket.post('/clear')
@jwt_required()
def clear():
    user_id = get_jwt_identity()
    sbm = SiteBasketModel()
    with db.transaction():
        sbm.clear_basket(user_id)
    return success_response(sbm.get_basket(user_id))


@site_basket.post('/merge')
@jwt_required()
def merge():
    items = body().get("items")
    user_id = get_jwt_identity()
    sbm = SiteBasketModel()
    sbm.merge_basket(user_id, items if isinstance(items, list) else [])
    return success_response(sbm.get_basket(user_id))
