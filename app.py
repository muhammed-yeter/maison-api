import logging

from flask import Flask, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

from database import DatabaseUnavailable, db
from extensions import config, log
from libs.ResponseLib import ApiError, error_response, success_response

from controllers.site.siteAddressCtrl import site_address
from controllers.site.siteAuthCtrl import site_auth
from controllers.site.siteBasketCtrl import site_basket
from controllers.site.siteCategoryCtrl import site_category
from controllers.site.siteCollectionCtrl import site_collection
from controllers.site.siteContactCtrl import site_contact
from controllers.site.siteContentCtrl import site_content
from controllers.site.siteNewsletterCtrl import site_newsletter
from controllers.site.siteNotificationCtrl import site_notification
from controllers.site.siteOrderCtrl import site_order
from controllers.site.siteProductCtrl import site_product
from controllers.site.sitePromoCodeCtrl import site_promo_code
from controllers.site.siteReviewCtrl import site_review
from controllers.site.siteSettingsCtrl import site_settings
from controllers.site.siteWishlistCtrl import site_wishlist

from controllers.authCtrl import auth
from controllers.categoryCtrl import category
from controllers.collectionCtrl import collection
from controllers.contactCtrl import contact
from controllers.contentCtrl import content
from controllers.customerCtrl import customer
from controllers.dashboardCtrl import dashboard
from controllers.newsletterCtrl import newsletter
from controllers.orderCtrl import order
from controllers.productCtrl import product
from controllers.promoCodeCtrl import promo_code
from controllers.reviewCtrl import review
from controllers.storeSettingsCtrl import store_settings

BLUEPRINTS = (
    site_address, site_auth, site_basket, site_category, site_collection, site_contact, site_content,
    site_newsletter, site_notification, site_order, site_product, site_promo_code, site_review,
    site_settings, site_wishlist,
    auth, category, collection, contact, content, customer, dashboard, newsletter, order, product,
    promo_code, review, store_settings,
)

def create_app() -> Flask:
    logging.basicConfig(level=logging.DEBUG if config.DEBUG else logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    app = Flask(__name__)
    if len(config.JWT_SECRET) < 32:
        log.error("JWT_SECRET is missing or shorter than 32 characters: sign-in will fail. "
                  "Run `python stuffs/stuff_secret_key.py` and put the result in .env.")
    if not config.DB_CONNECTION_STRING:
        log.error("DB_CONNECTION_STRING is not set in .env: every database call will answer 503.")
    app.json.sort_keys = False
    app.config["MAX_CONTENT_LENGTH"] = 11 * 1024 * 1024

    CORS(app, resources={r"/*": {"origins": config.CORS_ORIGINS}},
         allow_headers=["Content-Type", "Authorization"], max_age=600)

    app.db = db
    app.teardown_appcontext(db.close)

    for blueprint in BLUEPRINTS:
        app.register_blueprint(blueprint)

    @app.route('/')
    def index():
        return success_response({"name": "Maison API"})

    @app.route('/health')
    def health():
        db.scalar("SELECT 1")
        return success_response({"ok": True, "database": True})

    @app.before_request
    def limit_body():
        if request.content_length and request.content_length > 256 * 1024 and not request.path.endswith("/upload_image"):
            return error_response("That request is too large.", 413)

    @app.errorhandler(ApiError)
    def on_api_error(e: ApiError):
        return error_response(e.message, e.code, e.errors)

    @app.errorhandler(DatabaseUnavailable)
    def on_db_down(e: DatabaseUnavailable):
        log.error("Database unavailable: %s", e)
        return error_response("The shop can't reach its database right now. Please try again in a moment.", 503)

    @app.errorhandler(HTTPException)
    def on_http_error(e: HTTPException):
        if e.code == 404:
            return error_response(f"No route for {request.method} {request.path}.", 404)
        if e.code == 405:
            return error_response(f"{request.method} isn't allowed on {request.path}.", 405)
        if e.code == 413:
            return error_response("That request is too large.", 413)
        return error_response(e.description or "Request failed.", e.code or 500)

    @app.errorhandler(Exception)
    def on_unexpected(e: Exception):
        if type(e).__name__ == "IntegrityError":
            log.warning("Constraint stopped a write: %s", e)
            return error_response("That was just changed somewhere else. Refresh and try again.", 409)
        log.exception("Unhandled error on %s %s", request.method, request.path)
        return error_response("Something went wrong on our side. Please try again.", 500)

    return app


app = create_app()

if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
