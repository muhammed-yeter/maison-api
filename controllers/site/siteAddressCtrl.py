from flask import Blueprint

from database import db
from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteAddressModel import REQUIRED, SiteAddressModel
from utils.validation_util import body, require_int, text

site_address = Blueprint('site_address', __name__, url_prefix='/site/address')

LIMITS = {"label": 60, "first_name": 80, "last_name": 80, "phone": 40, "address": 300, "city": 120, "postcode": 20, "country": 80}
MISSING = "We couldn't find that address on your account."


def address_input(post: dict) -> dict:
    data = {k: text(post.get(k), n) for k, n in LIMITS.items()}
    errors = {k: "Required." for k in REQUIRED if not data[k]}
    if errors:
        raise ApiError(400, "Fill in every required field.", errors)
    data["is_default"] = bool(post.get("is_default"))
    return data


@site_address.get('/get_addresses')
@jwt_required()
def get_addresses():
    return success_response(SiteAddressModel().get_addresses(get_jwt_identity()))


@site_address.post('/create_address')
@jwt_required()
def create_address():
    data = address_input(body())
    user_id = get_jwt_identity()
    sam = SiteAddressModel()
    with db.transaction():
        sam.save_address(user_id, data)
    return success_response(sam.get_addresses(user_id), 201)


@site_address.post('/update_address')
@jwt_required()
def update_address():
    post = body()
    address_id = require_int(post.get("address_id"), "address_id", MISSING, 404)
    data = address_input(post)
    user_id = get_jwt_identity()
    sam = SiteAddressModel()
    with db.transaction():
        sam.save_address(user_id, data, address_id)
    return success_response(sam.get_addresses(user_id))


@site_address.post('/delete_address')
@jwt_required()
def delete_address():
    address_id = require_int(body().get("address_id"), "address_id", MISSING, 404)
    user_id = get_jwt_identity()
    sam = SiteAddressModel()
    sam.delete_address(user_id, address_id)
    return success_response(sam.get_addresses(user_id))


@site_address.post('/set_default_address')
@jwt_required()
def set_default_address():
    address_id = require_int(body().get("address_id"), "address_id", MISSING, 404)
    user_id = get_jwt_identity()
    sam = SiteAddressModel()
    sam.set_default_address(user_id, address_id)
    return success_response(sam.get_addresses(user_id))
