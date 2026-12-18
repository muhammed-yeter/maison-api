from flask import Blueprint, request

from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteNotificationModel import SiteNotificationModel
from utils.admin_util import flag, page_paging
from utils.validation_util import body, require_int

site_notification = Blueprint('site_notification', __name__, url_prefix='/site/notification')

MISSING = "That notification is gone."


@site_notification.get('/get_notifications')
@jwt_required()
def get_notifications():
    page, size = page_paging(20, 50)
    snm = SiteNotificationModel()
    kind = snm.valid_type(request.args.get("type"))
    unread = flag(request.args.get("unread")) is True
    return success_response(snm.get_notifications(get_jwt_identity(), kind=kind, unread_only=unread, page=page, page_size=size))


@site_notification.get('/get_unread_count')
@jwt_required()
def get_unread_count():
    return success_response({"count": SiteNotificationModel().get_unread_count(get_jwt_identity())})


@site_notification.post('/set_read')
@jwt_required()
def set_read():
    post = body()
    notification_id = require_int(post.get("notification_id"), "notification_id", MISSING, 404)
    is_read = flag(post.get("is_read"))
    if is_read is None:
        raise ApiError(400, "Send is_read as true or false.", {"is_read": "Use true or false."})
    return success_response(SiteNotificationModel().set_read(get_jwt_identity(), notification_id, is_read))


@site_notification.post('/read_all')
@jwt_required()
def read_all():
    user_id = get_jwt_identity()
    snm = SiteNotificationModel()
    changed = snm.read_all(user_id, snm.valid_type(body().get("type")))
    return success_response({"changed": changed, "unread_count": snm.get_unread_count(user_id)})


@site_notification.post('/delete')
@jwt_required()
def delete_notification():
    notification_id = require_int(body().get("notification_id"), "notification_id", MISSING, 404)
    user_id = get_jwt_identity()
    snm = SiteNotificationModel()
    snm.delete_notification(user_id, notification_id)
    return success_response({"unread_count": snm.get_unread_count(user_id)}, message="Notification removed.")
