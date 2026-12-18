from flask import Blueprint, g

from database import db
from libs.AuthLib import ADMINS_ONLY, BLOCKED, admin_required, close_session, open_session
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteUser import SiteUser, to_dto
from utils.validation_util import body, norm_email

auth = Blueprint('auth', __name__, url_prefix='/auth')

WRONG_LOGIN = "That email and password don't match an account."


@auth.post('/login')
def login():
    post = body()
    email = norm_email(post.get("email"))
    password = post.get("password") if isinstance(post.get("password"), str) else ""
    su = SiteUser()
    user_id = su.check_password(email, password) if email and password else None
    if user_id is None:
        raise ApiError(401, WRONG_LOGIN)
    if su.is_blocked(user_id):
        raise ApiError(403, BLOCKED)
    user = su.get_user(user_id)
    if user["role"] != "admin":
        raise ApiError(403, ADMINS_ONLY)
    with db.transaction():
        session = open_session(user_id, bool(post.get("remember")))
    return success_response({"user": to_dto(user), **session})


@auth.get('/me')
@admin_required
def me():
    return success_response(to_dto(SiteUser().get_user(g.user_id)))


@auth.post('/logout')
@admin_required
def logout():
    with db.transaction():
        close_session(g.session_id)
    return success_response(None)
