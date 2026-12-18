from flask import Blueprint

from libs.ResponseLib import success_response
from libs.site.SiteContentModel import SiteContentModel

site_content = Blueprint('site_content', __name__, url_prefix='/site/content')


@site_content.get('/get')
def get_content():
    return success_response(SiteContentModel().get_content())
