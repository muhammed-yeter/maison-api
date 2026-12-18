from flask import Blueprint, request

from libs.AuthLib import admin_required
from libs.ResponseLib import ApiError, success_response
from libs.ReviewModel import REVIEW_STATUSES, ReviewModel
from utils.admin_util import paging
from utils.validation_util import body, require_int, text

review = Blueprint('review', __name__, url_prefix='/review')

NOT_FOUND = "That review doesn't exist."
STATUS_WORDS = {"approved": "Review approved. It shows in the shop now.", "hidden": "Review hidden from the shop.",
                "pending": "Review moved back to waiting."}


@review.get('/get_reviews')
@admin_required
def get_reviews():
    skip, limit = paging()
    status = text(request.args.get("status")).lower() or None
    if status and status not in REVIEW_STATUSES:
        raise ApiError(400, f"status can be {', '.join(REVIEW_STATUSES)}.")
    return success_response(ReviewModel().get_reviews(status=status, q=text(request.args.get("q"), 100), skip=skip, limit=limit))


@review.post('/change_status')
@admin_required
def change_review_status():
    post = body()
    review_id = require_int(post.get("review_id"), "review_id", NOT_FOUND, 404)
    status = text(post.get("status")).lower()
    if status not in REVIEW_STATUSES:
        raise ApiError(400, f"status can be {', '.join(REVIEW_STATUSES)}.", {"status": "Pick a status."})
    ReviewModel().change_review_status(review_id, status)
    return success_response({"id": review_id, "status": status}, message=STATUS_WORDS[status])


@review.post('/delete')
@admin_required
def delete_review():
    review_id = require_int(body().get("review_id"), "review_id", NOT_FOUND, 404)
    ReviewModel().delete_review(review_id)
    return success_response(None, message="Review deleted.")
