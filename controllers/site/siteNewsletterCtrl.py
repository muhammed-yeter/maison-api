from flask import Blueprint

from database import db
from libs.AuthLib import jwt_required
from libs.ResponseLib import success_response
from libs.site.SiteNewsletterModel import SiteNewsletterModel
from utils.validation_util import body, require_email

site_newsletter = Blueprint('site_newsletter', __name__, url_prefix='/site/newsletter')


@site_newsletter.post('/subscribe')
@jwt_required(optional=True)
def subscribe():
    email = require_email(body().get("email"))
    with db.transaction():
        SiteNewsletterModel().subscribe(email)
    return success_response(None, 201)
