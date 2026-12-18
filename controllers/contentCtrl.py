from flask import Blueprint

from libs.AuthLib import admin_required
from libs.ContentModel import ContentModel
from libs.ResponseLib import success_response
from utils.validation_util import body, text

content = Blueprint('content', __name__, url_prefix='/content')


@content.get('/get_pages')
@admin_required
def get_pages():
    return success_response(ContentModel().get_pages())


@content.post('/update_page')
@admin_required
def update_page():
    post = body()
    return success_response(ContentModel().update_page(text(post.get("page_key"), 40), post), message="Page saved.")


@content.get('/get_size_tables')
@admin_required
def get_size_tables():
    return success_response(ContentModel().get_size_tables())


@content.post('/update_size_table')
@admin_required
def update_size_table():
    post = body()
    return success_response(ContentModel().update_size_table(text(post.get("table_key"), 10), post), message="Size table saved.")


@content.get('/get_banners')
@admin_required
def get_banners():
    return success_response(ContentModel().get_banners())


@content.post('/update_banner')
@admin_required
def update_banner():
    post = body()
    return success_response(ContentModel().update_banner(text(post.get("placement"), 10), post), message="Banner saved.")
