from flask import Blueprint, request

from libs.ResponseLib import ApiError, success_response
from libs.site.SiteProductModel import SiteProductModel
from utils.validation_util import require_int

site_collection = Blueprint('site_collection', __name__, url_prefix='/site/collection')

NOT_FOUND = "We couldn't find that collection."


@site_collection.get('/get_collections')
def get_collections():
    return success_response(SiteProductModel().get_collections())


@site_collection.get('/get_collection')
def get_collection():
    collection_id = require_int(request.args.get("collection_id"), "collection_id", NOT_FOUND, 404)
    found = SiteProductModel().get_collections(collection_id)
    if not found:
        raise ApiError(404, NOT_FOUND)
    return success_response(found[0])
