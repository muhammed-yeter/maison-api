from flask import Blueprint, request

from libs.AuthLib import admin_required
from libs.CouponModel import PROMO_NOT_FOUND, CouponModel
from libs.ResponseLib import ApiError, success_response
from utils.admin_util import flag
from utils.validation_util import body, require_int

promo_code = Blueprint('promo_code', __name__, url_prefix='/promo_code')


@promo_code.get('/get_promo_codes')
@admin_required
def get_coupons():
    return success_response(CouponModel().get_coupons())


@promo_code.get('/get_promo_code')
@admin_required
def get_coupon():
    promo_id = require_int(request.args.get("promo_code_id"), "promo_code_id", PROMO_NOT_FOUND, 404)
    found = CouponModel().get_coupon(promo_id)
    if not found:
        raise ApiError(404, PROMO_NOT_FOUND)
    return success_response(found)


@promo_code.post('/create')
@admin_required
def create_coupon():
    cm = CouponModel()
    return success_response(cm.create_coupon(cm.parse_coupon(body())), 201, "Promo code added.")


@promo_code.post('/update')
@admin_required
def update_coupon():
    post = body()
    promo_id = require_int(post.get("promo_code_id"), "promo_code_id", PROMO_NOT_FOUND, 404)
    cm = CouponModel()
    return success_response(cm.update_coupon(promo_id, cm.parse_coupon(post)), message="Promo code saved.")


@promo_code.post('/toggle')
@admin_required
def toggle_coupon():
    post = body()
    promo_id = require_int(post.get("promo_code_id"), "promo_code_id", PROMO_NOT_FOUND, 404)
    on = flag(post.get("is_active"))
    if on is None:
        raise ApiError(400, "is_active must be true or false.", {"is_active": "Use true or false."})
    return success_response(CouponModel().toggle_coupon(promo_id, on), message="Code switched on." if on else "Code switched off.")


@promo_code.post('/delete')
@admin_required
def delete_coupon():
    promo_id = require_int(body().get("promo_code_id"), "promo_code_id", PROMO_NOT_FOUND, 404)
    CouponModel().delete_coupon(promo_id)
    return success_response(None, message="Promo code deleted.")
