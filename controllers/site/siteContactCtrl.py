from flask import Blueprint, request

from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteContactModel import NOT_FOUND, SiteContactModel, thread
from utils.validation_util import body, require_int

site_contact = Blueprint('site_contact', __name__, url_prefix='/site/contact')


@site_contact.post('/create')
@jwt_required(optional=True)
def create_contact_form():
    created = SiteContactModel().create_message(body(), get_jwt_identity())
    return success_response(created, 201, "Thanks, your message is with us. We reply within one working day.")


@site_contact.get('/get_messages')
@jwt_required()
def get_messages():
    return success_response(SiteContactModel().get_messages(get_jwt_identity()))


@site_contact.get('/get_message')
@jwt_required()
def get_message():
    message_id = require_int(request.args.get("message_id"), "message_id", NOT_FOUND, 404)
    found = thread(message_id, get_jwt_identity())
    if not found:
        raise ApiError(404, NOT_FOUND)
    return success_response(found)


@site_contact.post('/reply')
@jwt_required()
def reply_contact_form():
    post = body()
    message_id = require_int(post.get("message_id"), "message_id", NOT_FOUND, 404)
    user_id = get_jwt_identity()
    SiteContactModel().reply_message(user_id, message_id, post)
    return success_response(thread(message_id, user_id), 201, "Reply sent.")
