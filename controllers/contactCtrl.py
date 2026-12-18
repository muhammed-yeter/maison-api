from flask import Blueprint, g, request

from libs.AuthLib import admin_required
from libs.ContactModel import SORTS, ContactModel
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteContactModel import NOT_FOUND, STATUSES, thread
from utils.admin_util import paging
from utils.validation_util import body, require_int, text

contact = Blueprint('contact', __name__, url_prefix='/contact')


@contact.get('/get_contact_forms')
@admin_required
def get_contact_forms():
    skip, limit = paging()
    args = request.args
    status = text(args.get("status")).lower() or None
    if status and status not in STATUSES:
        raise ApiError(400, f"status can be {', '.join(STATUSES)}.")
    who = text(args.get("who")).lower() or None
    if who not in (None, "customers", "guests"):
        raise ApiError(400, "who can be customers or guests.")
    if args.get("sort") not in (None, "", *SORTS):
        raise ApiError(400, f"sort can be {', '.join(SORTS)}.")
    return success_response(ContactModel().get_contact_forms(status=status, q=text(args.get("q"), 100), who=who,
                                                             sort=args.get("sort"), skip=skip, limit=limit))


@contact.get('/get_counts')
@admin_required
def get_counts():
    return success_response(ContactModel().get_counts())


@contact.get('/get_contact_form')
@admin_required
def get_contact_form():
    form_id = require_int(request.args.get("contact_form_id"), "contact_form_id", NOT_FOUND, 404)
    found = thread(form_id)
    if not found:
        raise ApiError(404, NOT_FOUND)
    return success_response(found)


@contact.post('/reply')
@admin_required
def reply_contact_form():
    post = body()
    form_id = require_int(post.get("contact_form_id"), "contact_form_id", NOT_FOUND, 404)
    result = ContactModel().reply_contact_form(form_id, post, g.user_id, g.admin_name)
    message = ("Reply sent. It's in the customer's inbox." if result["notified"]
               else "Reply saved. This sender has no account, so email them the answer too.")
    return success_response(thread(form_id), 201, message)


@contact.post('/change_status')
@admin_required
def change_contact_form_status():
    post = body()
    form_id = require_int(post.get("contact_form_id"), "contact_form_id", NOT_FOUND, 404)
    status = text(post.get("status")).lower()
    ContactModel().change_status(form_id, status)
    return success_response(thread(form_id), message=f"Marked {status}.")


@contact.post('/delete')
@admin_required
def delete_contact_form():
    form_id = require_int(body().get("contact_form_id"), "contact_form_id", NOT_FOUND, 404)
    ContactModel().delete_contact_form(form_id)
    return success_response(None, message="Message deleted.")
