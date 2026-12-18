from flask import Blueprint, Response, request

from libs.AuthLib import admin_required
from libs.NewsletterModel import NewsletterModel
from libs.ResponseLib import success_response
from utils.admin_util import paging
from utils.validation_util import body, require_int, text

newsletter = Blueprint('newsletter', __name__, url_prefix='/newsletter')

NOT_FOUND = "That subscriber isn't on the list."


@newsletter.get('/get_subscribers')
@admin_required
def get_subscribers():
    skip, limit = paging(50, 200)
    return success_response(NewsletterModel().get_subscribers(q=text(request.args.get("q"), 100), skip=skip, limit=limit))


@newsletter.get('/export')
@admin_required
def export():
    return Response(NewsletterModel().export_subscribers(text(request.args.get("q"), 100)), mimetype="text/csv",
                    headers={"Content-Disposition": 'attachment; filename="newsletter-subscribers.csv"',
                             "Cache-Control": "no-store"})


@newsletter.post('/delete')
@admin_required
def delete_subscriber():
    subscription_id = require_int(body().get("subscription_id"), "subscription_id", NOT_FOUND, 404)
    NewsletterModel().delete_subscriber(subscription_id)
    return success_response(None, message="Removed from the newsletter.")
