from flask import Blueprint, request

from libs.AuthLib import get_jwt_identity, jwt_required
from libs.ResponseLib import ApiError, success_response
from libs.site.SiteReviewModel import SiteReviewModel
from utils.validation_util import body, require_int, text, to_int

site_review = Blueprint('site_review', __name__, url_prefix='/site/review')

PIECE_MISSING = "We couldn't find that piece."


@site_review.get('/get_my_review')
@jwt_required()
def get_my_review():
    product_id = require_int(request.args.get("product_id"), "product_id", PIECE_MISSING, 404)
    return success_response(SiteReviewModel().get_my_review(get_jwt_identity(), product_id))


@site_review.post('/create')
@jwt_required()
def create_review():
    post = body()
    product_id = require_int(post.get("product_id"), "product_id", PIECE_MISSING, 404)
    rating = to_int(post.get("rating"))
    title, text_body = text(post.get("title")), text(post.get("body"))
    errors = {}
    if rating is None or isinstance(post.get("rating"), bool) or not 1 <= rating <= 5:
        errors["rating"] = "Choose from 1 to 5 stars."
    if not title:
        errors["title"] = "Give your review a title."
    elif len(title) > 160:
        errors["title"] = "Use 160 characters or fewer."
    if len(text_body) < 10:
        errors["body"] = "Write at least 10 characters."
    elif len(text_body) > 2000:
        errors["body"] = "Use 2,000 characters or fewer."
    if errors:
        raise ApiError(400, next(iter(errors.values())), errors)
    review = SiteReviewModel().create_review(get_jwt_identity(), product_id, rating, title, text_body)
    return success_response(review, 201, "Thanks. Your review will appear once we've checked it.")
