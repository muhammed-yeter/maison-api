from flask import Blueprint, g, request

from libs.AuthLib import admin_required
from libs.CustomerModel import NOT_FOUND, ROLES, SORTS, CustomerModel
from libs.ResponseLib import ApiError, success_response
from utils.admin_util import Fields, paging
from utils.validation_util import body, require_int, text

customer = Blueprint('customer', __name__, url_prefix='/customer')


@customer.get('/get_customers')
@admin_required
def get_customers():
    skip, limit = paging()
    args = request.args
    role = text(args.get("role")).lower() or None
    if role and role not in ROLES:
        raise ApiError(400, "role can be customer or admin.")
    if args.get("sort") not in (None, "", *SORTS):
        raise ApiError(400, f"sort can be {', '.join(SORTS)}.")
    status = text(args.get("status")).lower()
    if status not in ("", "active", "blocked"):
        raise ApiError(400, "status can be active or blocked.")
    return success_response(CustomerModel().get_customers(q=text(args.get("q"), 100), role=role,
                                                          blocked={"": None, "active": False, "blocked": True}[status],
                                                          sort=args.get("sort"), skip=skip, limit=limit))


@customer.get('/get_customer')
@admin_required
def get_customer():
    customer_id = require_int(request.args.get("customer_id"), "customer_id", NOT_FOUND, 404)
    found = CustomerModel().get_customer(customer_id)
    if not found:
        raise ApiError(404, NOT_FOUND)
    return success_response(found)


@customer.post('/change_role')
@admin_required
def change_role():
    post = body()
    customer_id = require_int(post.get("customer_id"), "customer_id", NOT_FOUND, 404)
    role = text(post.get("role")).lower()
    if role not in ROLES:
        raise ApiError(400, "role can be customer or admin.", {"role": "Pick a role."})
    cm = CustomerModel()
    cm.change_role(customer_id, role, g.user_id)
    return success_response(cm.get_customer(customer_id)["user"], message="Role changed.")


@customer.post('/block')
@admin_required
def block():
    post = body()
    customer_id = require_int(post.get("customer_id"), "customer_id", NOT_FOUND, 404)
    f = Fields(post)
    if "blocked" not in f.src:
        f.fail("blocked", "Required.")
    blocked = f.boolean("blocked", False)
    reason = f.text("reason", 300)
    f.check()
    cm = CustomerModel()
    cm.block_customer(customer_id, blocked, reason, g.user_id)
    return success_response(cm.get_customer(customer_id), message="Account blocked." if blocked else "Account unblocked.")
