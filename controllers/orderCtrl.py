from flask import Blueprint, g, request

from libs.AuthLib import admin_required
from libs.OrderModel import NOT_FOUND, SORTS, STATUSES, OrderModel, parse_day
from libs.ResponseLib import ApiError, success_response
from utils.admin_util import paging
from utils.validation_util import body, text

order = Blueprint('order', __name__, url_prefix='/order')


def order_number(value) -> str:
    number = text(value, 16).upper()
    if not number:
        raise ApiError(404, NOT_FOUND, {"order_number": "Required."})
    return number


@order.get('/get_orders')
@admin_required
def get_orders():
    skip, limit = paging()
    args = request.args
    status = text(args.get("status")).lower() or None
    if status and status not in STATUSES:
        raise ApiError(400, f"status can be {', '.join(STATUSES)}.")
    if args.get("sort") not in (None, "", *SORTS):
        raise ApiError(400, f"sort can be {', '.join(SORTS)}.")
    days = {}
    for key in ("from", "to"):
        raw = args.get(key)
        days[key] = parse_day(raw) if raw else None
        if raw and days[key] is None:
            raise ApiError(400, f"Use YYYY-MM-DD for {key}.")
    return success_response(OrderModel().get_orders(status=status, q=text(args.get("q"), 100), day_from=days["from"],
                                                    day_to=days["to"], sort=args.get("sort"), skip=skip, limit=limit))


@order.get('/get_order')
@admin_required
def get_order():
    result = OrderModel().get_order(order_number(request.args.get("order_number")))
    if not result:
        raise ApiError(404, NOT_FOUND)
    return success_response(result)


@order.post('/change_order_status')
@admin_required
def change_order_status():
    post = body()
    number = order_number(post.get("order_number"))
    status = text(post.get("status")).lower()
    if status not in STATUSES:
        raise ApiError(400, f"status can be {', '.join(STATUSES)}.", {"status": "Pick a status."})
    om = OrderModel()
    om.change_order_status(number, status, text(post.get("note"), 300), g.user_id, g.admin_name)
    return success_response(om.get_order(number), message=f"Order marked {status}.")
