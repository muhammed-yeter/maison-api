from decimal import Decimal, InvalidOperation

from flask import Blueprint

from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteCouponModel import SiteCouponModel
from libs.site.SiteSettingsModel import SiteSettingsModel
from utils.validation_util import body, norm_email, text

site_promo_code = Blueprint('site_promo_code', __name__, url_prefix='/site/promo_code')


@site_promo_code.post('/check')
@jwt_required(optional=True)
def check():
    post = body()
    try:
        subtotal = Decimal(str(post.get("subtotal"))).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        raise ApiError(400, "subtotal is required.", {"subtotal": "Required."})
    if subtotal < 0:
        raise ApiError(400, "subtotal can't be negative.", {"subtotal": "0 or more."})
    currency = SiteSettingsModel().get_settings()["currency"]
    spm = SiteCouponModel()
    applied = spm.apply_coupon(text(post.get("code"), 40), subtotal, currency, get_jwt_identity(),
                                   norm_email(post.get("email")) or None)
    return success_response(spm.to_dto(applied["row"], applied["discount"]))
