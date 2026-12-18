from flask import Blueprint

from libs.AuthLib import admin_required
from libs.CollectionModel import COLLECTION_GONE, CollectionModel
from libs.ResponseLib import success_response
from utils.upload_util import upload_image
from utils.validation_util import body, require_int

collection = Blueprint('collection', __name__, url_prefix='/collection')


def saved_message(base: str, notified: int) -> str:
    if notified:
        return f"{base} {notified} customer{'s' if notified != 1 else ''} got a new-collection notification."
    return base


@collection.get('/get_collections')
@admin_required
def get_collections():
    return success_response(CollectionModel().get_collections())


@collection.post('/create')
@admin_required
def create_collection():
    cm = CollectionModel()
    saved = cm.create_collection(cm.parse_collection(body()))
    return success_response(cm.get_collection(saved["id"]), 201, saved_message("Collection created.", saved["notified"]))


@collection.post('/update')
@admin_required
def update_collection():
    post = body()
    collection_id = require_int(post.get("collection_id"), "collection_id", COLLECTION_GONE, 404)
    cm = CollectionModel()
    saved = cm.update_collection(collection_id, cm.parse_collection(post))
    return success_response(cm.get_collection(collection_id), message=saved_message("Collection saved.", saved["notified"]))


@collection.post('/delete')
@admin_required
def delete_collection():
    collection_id = require_int(body().get("collection_id"), "collection_id", COLLECTION_GONE, 404)
    CollectionModel().delete_collection(collection_id)
    return success_response(None, message="Collection deleted.")


@collection.post('/upload_image')
@admin_required
def upload_collection_image():
    return upload_image()
