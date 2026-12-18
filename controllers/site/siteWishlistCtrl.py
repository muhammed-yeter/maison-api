from flask import Blueprint

from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import success_response
from libs.site.SiteWishlistModel import SiteWishlistModel
from utils.validation_util import body, require_int

site_wishlist = Blueprint('site_wishlist', __name__, url_prefix='/site/wishlist')

NOT_FOUND = "We couldn't find that piece."


@site_wishlist.get('/get_wishlist')
@jwt_required()
def get_wishlist():
    return success_response(SiteWishlistModel().get_wishlist(get_jwt_identity()))


@site_wishlist.post('/add_item')
@jwt_required()
def add_item():
    product_id = require_int(body().get("product_id"), "product_id", NOT_FOUND, 404)
    user_id = get_jwt_identity()
    swm = SiteWishlistModel()
    swm.add_item(user_id, product_id)
    return success_response(swm.get_wishlist(user_id))


@site_wishlist.post('/remove_item')
@jwt_required()
def remove_item():
    product_id = require_int(body().get("product_id"), "product_id", NOT_FOUND, 404)
    user_id = get_jwt_identity()
    swm = SiteWishlistModel()
    swm.remove_item(user_id, product_id)
    return success_response(swm.get_wishlist(user_id))


@site_wishlist.post('/merge')
@jwt_required()
def merge():
    ids = body().get("product_ids")
    user_id = get_jwt_identity()
    swm = SiteWishlistModel()
    swm.merge_wishlist(user_id, ids if isinstance(ids, list) else [])
    return success_response(swm.get_wishlist(user_id))
