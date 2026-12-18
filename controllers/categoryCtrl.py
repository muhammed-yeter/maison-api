from flask import Blueprint

from libs.AuthLib import admin_required
from libs.CategoryModel import CATEGORY_GONE, CategoryModel
from libs.ResponseLib import success_response
from utils.validation_util import body, require_int

category = Blueprint('category', __name__, url_prefix='/category')


@category.get('/get_categories')
@admin_required
def get_categories():
    return success_response(CategoryModel().get_categories())


@category.post('/create')
@admin_required
def create_category():
    cm = CategoryModel()
    new_id = cm.create_category(cm.parse_category(body()))
    return success_response(cm.get_category(new_id), 201, "Category created.")


@category.post('/update')
@admin_required
def update_category():
    post = body()
    category_id = require_int(post.get("category_id"), "category_id", CATEGORY_GONE, 404)
    cm = CategoryModel()
    cm.update_category(category_id, cm.parse_category(post))
    return success_response(cm.get_category(category_id), message="Category saved.")


@category.post('/delete')
@admin_required
def delete_category():
    category_id = require_int(body().get("category_id"), "category_id", CATEGORY_GONE, 404)
    CategoryModel().delete_category(category_id)
    return success_response(None, message="Category deleted.")
