from flask import Blueprint, g

from database import db
from extensions import config
from libs.AuthLib import BLOCKED, close_session, get_jwt_identity, jwt_required, open_session
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteNewsletterModel import SiteNewsletterModel
from libs.site.SiteUser import SiteUser, to_dto
from utils.validation_util import body, is_email, norm_email, text

site_auth = Blueprint('site_auth', __name__, url_prefix='/site/auth')

WRONG_LOGIN = "That email and password don't match an account."


def auth_result(user_id: int, remember: bool) -> dict:
    session = open_session(user_id, remember)
    return {"user": to_dto(SiteUser().get_user(user_id)), **session}


@site_auth.post('/register')
def register():
    post = body()
    first, last, email = text(post.get("first_name"), 80), text(post.get("last_name"), 80), norm_email(post.get("email"))
    password = post.get("password") if isinstance(post.get("password"), str) else ""
    errors = {}
    if not first:
        errors["first_name"] = "Enter your first name."
    if not last:
        errors["last_name"] = "Enter your last name."
    if not is_email(email):
        errors["email"] = "Enter a valid email address."
    if len(password) < config.MIN_PASSWORD:
        errors["password"] = f"Use at least {config.MIN_PASSWORD} characters."
    elif len(password) > 256:
        errors["password"] = "Use 256 characters or fewer."
    if errors:
        raise ApiError(400, next(iter(errors.values())), errors)
    su = SiteUser()
    with db.transaction():
        if su.is_email_taken(email):
            raise ApiError(409, "An account with this email already exists. Sign in instead.")
        user_id = su.create_user(first, last, email, password)
        if post.get("newsletter"):
            SiteNewsletterModel().subscribe(email)
        su.claim_guest_orders(user_id, email)
        result = auth_result(user_id, post.get("remember") is not False)
    return success_response(result, 201)


@site_auth.post('/login')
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
    with db.transaction():
        su.claim_guest_orders(user_id, email)
        result = auth_result(user_id, bool(post.get("remember")))
    return success_response(result)


@site_auth.post('/logout')
@jwt_required()
def logout():
    with db.transaction():
        close_session(g.session_id)
    return success_response(None)


@site_auth.get('/me')
@jwt_required()
def me():
    return success_response(to_dto(SiteUser().get_user(get_jwt_identity())))


@site_auth.post('/update')
@jwt_required()
def update_profile():
    post = body()
    first, last = text(post.get("first_name"), 80), text(post.get("last_name"), 80)
    if not first or not last:
        raise ApiError(400, "Enter your first and last name.", {"first_name": "Required.", "last_name": "Required."})
    user_id = get_jwt_identity()
    su = SiteUser()
    with db.transaction():
        su.update_profile(user_id, first, last, text(post.get("phone"), 40))
    return success_response(to_dto(su.get_user(user_id)))


@site_auth.post('/update_preferences')
@jwt_required()
def update_preferences():
    post = body()
    sizes = post.get("sizes") if isinstance(post.get("sizes"), dict) else {}
    user_id = get_jwt_identity()
    su = SiteUser()
    with db.transaction():
        su.update_preferences(user_id, text(sizes.get("letter"), 10) or None, text(sizes.get("waist"), 10) or None)
        SiteNewsletterModel().set_subscription(su.get_user(user_id)["email"], bool(post.get("newsletter")))
        user = su.get_user(user_id)
    return success_response(to_dto(user))
