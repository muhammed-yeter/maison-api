from flask import Blueprint, request

from libs.ResponseLib import ApiError, success_response
from libs.site.SiteProductModel import SiteProductModel
from utils.validation_util import require_int, text, to_int, to_number

site_product = Blueprint('site_product', __name__, url_prefix='/site/product')

NOT_FOUND = "We couldn't find that piece."


@site_product.get('/get_products')
def get_products():
    args = request.args
    gender = args.get("gender")
    result = SiteProductModel().get_products(
        category=to_int(args.get("category")),
        gender=gender if gender in ("women", "men", "unisex") else None,
        q=text(args.get("q"), 200) or None,
        sale=args.get("sale") == "true",
        size=text(args.get("size"), 20) or None,
        colour=text(args.get("colour"), 60) or None,
        min_price=to_number(args.get("min_price")),
        max_price=to_number(args.get("max_price")),
        sort=args.get("sort"),
        page=max(1, to_int(args.get("page"), 1) or 1),
        page_size=min(500, max(1, to_int(args.get("page_size"), 48) or 48)),
    )
    return success_response(result)


@site_product.get('/get_product')
def get_product():
    product_id = require_int(request.args.get("product_id"), "product_id", NOT_FOUND, 404)
    result = SiteProductModel().get_product(product_id)
    if not result:
        raise ApiError(404, NOT_FOUND)
    return success_response(result)
