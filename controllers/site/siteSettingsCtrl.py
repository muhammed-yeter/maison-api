from flask import Blueprint

from libs.ResponseLib import success_response
from libs.site.SiteSettingsModel import SiteSettingsModel

site_settings = Blueprint('site_settings', __name__, url_prefix='/site/settings')


@site_settings.get('/get')
def get_settings():
    return success_response(SiteSettingsModel().get_settings())
