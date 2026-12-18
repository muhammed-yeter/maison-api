from flask import Blueprint

from libs.ResponseLib import success_response
from libs.site.SiteProductModel import SiteProductModel

site_category = Blueprint('site_category', __name__, url_prefix='/site/category')


@site_category.get('/get_categories')
def get_categories():
    return success_response(SiteProductModel().get_categories())
