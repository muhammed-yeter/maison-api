from flask import Blueprint, request

from libs.AuthLib import admin_required
from libs.ProductModel import NOT_FOUND, SORTS, ProductModel
from libs.ResponseLib import ApiError, success_response
from utils.admin_util import Fields, flag, paging
from utils.upload_util import upload_image
from utils.validation_util import body, require_int, text, to_int

product = Blueprint('product', __name__, url_prefix='/product')

VARIANT_MISSING = "That variant doesn't exist."


@product.get('/get_products')
@admin_required
def get_products():
    skip, limit = paging()
    args = request.args
    stock = args.get("stock")
    active = args.get("active")
    if stock not in (None, "", "low", "out"):
        raise ApiError(400, "stock can be low or out.")
    if args.get("sort") not in (None, "", *SORTS):
        raise ApiError(400, f"sort can be {', '.join(SORTS)}.")
    low = to_int(args.get("low_stock"), 5)
    return success_response(ProductModel().get_products(
        q=text(args.get("q"), 100), category=to_int(args.get("category")),
        active=None if active in (None, "") else flag(active), stock=stock or None,
        low=max(0, min(1000, 5 if low is None else low)), sort=args.get("sort"), skip=skip, limit=limit,
    ))


@product.get('/get_product')
@admin_required
def get_product():
    product_id = require_int(request.args.get("product_id"), "product_id", NOT_FOUND, 404)
    result = ProductModel().get_product(product_id)
    if not result:
        raise ApiError(404, NOT_FOUND)
    return success_response(result)


@product.post('/create')
@admin_required
def create_product():
    pm = ProductModel()
    new_id = pm.create_product(pm.parse_product(body()))
    return success_response(pm.get_product(new_id), 201, "Product created.")


@product.post('/update')
@admin_required
def update_product():
    post = body()
    product_id = require_int(post.get("product_id"), "product_id", NOT_FOUND, 404)
    pm = ProductModel()
    pm.update_product(product_id, pm.parse_product(post))
    return success_response(pm.get_product(product_id), message="Product saved.")


@product.post('/hide_or_show')
@admin_required
def hide_or_show_product():
    post = body()
    product_id = require_int(post.get("product_id"), "product_id", NOT_FOUND, 404)
    f = Fields(post)
    is_active = f.boolean("is_active", None) if "is_active" in f.src else None
    is_new = f.boolean("is_new", None) if "is_new" in f.src else None
    f.check()
    if is_active is None and is_new is None:
        raise ApiError(400, "Send is_active or is_new.")
    pm = ProductModel()
    pm.hide_or_show_product(product_id, is_active, is_new)
    return success_response(pm.get_product(product_id))


@product.post('/delete')
@admin_required
def delete_product():
    product_id = require_int(body().get("product_id"), "product_id", NOT_FOUND, 404)
    ProductModel().delete_product(product_id)
    return success_response(None, message="Product deleted.")


@product.post('/update_variant')
@admin_required
def update_variant():
    post = body()
    variant_id = require_int(post.get("variant_id"), "variant_id", VARIANT_MISSING, 404)
    f = Fields(post)
    stock = f.integer("stock", 0, 1_000_000)
    sku = f.text("sku", 40).upper() if "sku" in post else None
    if "sku" in post and not sku:
        f.fail("sku", "Required.")
    f.check()
    if stock is None and sku is None:
        raise ApiError(400, "Send stock or sku.")
    return success_response(ProductModel().update_variant(variant_id, stock=stock, sku=sku))


@product.post('/bulk_discount')
@admin_required
def bulk_discount():
    result = ProductModel().apply_bulk_discount(body())
    message = "Discount cleared." if result["discount_type"] is None else "Discount applied."
    return success_response(result, message=f"{message} {result['updated']} products changed.")


@product.post('/upload_image')
@admin_required
def upload_product_image():
    return upload_image()
