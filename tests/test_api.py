import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ["DB_CONNECTION_STRING"] = ""
os.environ["JWT_SECRET"] = "test-secret-" + "x" * 40

import extensions  # noqa: E402
extensions.config.DB_CONNECTION_STRING = ""
extensions.config.JWT_SECRET = os.environ["JWT_SECRET"]

from app import app  # noqa: E402
from libs import AuthLib  # noqa: E402


class ApiTests(unittest.TestCase):
    def setUp(self):
        extensions.config.DB_CONNECTION_STRING = ""
        self.client = app.test_client()

    def assertEnvelope(self, res, code, status):
        self.assertEqual(res.status_code, code, res.get_data(as_text=True))
        body = res.get_json()
        self.assertIs(body["status"], status)
        if not status:
            self.assertTrue(body["message"])
        return body

    def routes(self):
        return {(m, r.rule) for r in app.url_map.iter_rules() for m in r.methods if m not in ("HEAD", "OPTIONS")}

    def test_every_site_route_is_registered(self):
        expected = {
            ("GET", "/"), ("GET", "/health"), ("GET", "/site/settings/get"), ("GET", "/site/content/get"),
            ("POST", "/site/auth/register"), ("POST", "/site/auth/login"), ("POST", "/site/auth/logout"), ("GET", "/site/auth/me"),
            ("POST", "/site/auth/update"), ("POST", "/site/auth/update_preferences"), ("POST", "/site/newsletter/subscribe"),
            ("GET", "/site/product/get_products"), ("GET", "/site/product/get_product"), ("GET", "/site/category/get_categories"),
            ("GET", "/site/collection/get_collections"), ("GET", "/site/collection/get_collection"),
            ("GET", "/site/basket/get_basket"), ("POST", "/site/basket/add_item"), ("POST", "/site/basket/update_item"),
            ("POST", "/site/basket/remove_item"), ("POST", "/site/basket/clear"), ("POST", "/site/basket/merge"),
            ("GET", "/site/wishlist/get_wishlist"), ("POST", "/site/wishlist/add_item"), ("POST", "/site/wishlist/remove_item"),
            ("POST", "/site/wishlist/merge"),
            ("GET", "/site/address/get_addresses"), ("POST", "/site/address/create_address"), ("POST", "/site/address/update_address"),
            ("POST", "/site/address/delete_address"), ("POST", "/site/address/set_default_address"),
            ("POST", "/site/order/create"), ("GET", "/site/order/get_orders"), ("GET", "/site/order/get_order"), ("POST", "/site/order/cancel"),
            ("POST", "/site/contact/create"), ("GET", "/site/contact/get_messages"), ("GET", "/site/contact/get_message"),
            ("POST", "/site/contact/reply"),
            ("GET", "/site/notification/get_notifications"), ("GET", "/site/notification/get_unread_count"),
            ("POST", "/site/notification/set_read"), ("POST", "/site/notification/read_all"), ("POST", "/site/notification/delete"),
            ("GET", "/site/review/get_my_review"), ("POST", "/site/review/create"), ("POST", "/site/promo_code/check"),
        }
        self.assertEqual(expected - self.routes(), set())

    def test_every_admin_route_is_registered(self):
        expected = {
            ("POST", "/auth/login"), ("GET", "/auth/me"), ("POST", "/auth/logout"), ("GET", "/dashboard/get_dashboard"),
            ("GET", "/product/get_products"), ("GET", "/product/get_product"), ("POST", "/product/create"),
            ("POST", "/product/update"), ("POST", "/product/hide_or_show"), ("POST", "/product/delete"),
            ("POST", "/product/update_variant"), ("POST", "/product/bulk_discount"), ("POST", "/product/upload_image"),
            ("GET", "/category/get_categories"), ("POST", "/category/create"), ("POST", "/category/update"), ("POST", "/category/delete"),
            ("GET", "/collection/get_collections"), ("POST", "/collection/create"), ("POST", "/collection/update"),
            ("POST", "/collection/delete"), ("POST", "/collection/upload_image"),
            ("GET", "/order/get_orders"), ("GET", "/order/get_order"), ("POST", "/order/change_order_status"),
            ("GET", "/customer/get_customers"), ("GET", "/customer/get_customer"), ("POST", "/customer/change_role"),
            ("POST", "/customer/block"), ("GET", "/settings/get_settings"), ("POST", "/settings/update"),
            ("GET", "/contact/get_contact_forms"), ("GET", "/contact/get_counts"), ("GET", "/contact/get_contact_form"),
            ("POST", "/contact/reply"), ("POST", "/contact/change_status"), ("POST", "/contact/delete"),
            ("GET", "/content/get_pages"), ("POST", "/content/update_page"), ("GET", "/content/get_size_tables"),
            ("POST", "/content/update_size_table"), ("GET", "/content/get_banners"), ("POST", "/content/update_banner"),
            ("GET", "/newsletter/get_subscribers"), ("GET", "/newsletter/export"), ("POST", "/newsletter/delete"),
            ("GET", "/promo_code/get_promo_codes"), ("GET", "/promo_code/get_promo_code"), ("POST", "/promo_code/create"),
            ("POST", "/promo_code/update"), ("POST", "/promo_code/toggle"), ("POST", "/promo_code/delete"),
            ("GET", "/review/get_reviews"), ("POST", "/review/change_status"), ("POST", "/review/delete"),
        }
        self.assertEqual(expected - self.routes(), set())
        self.assertFalse([r for _, r in self.routes() if r.startswith("/api")])
        open_admin = {"/auth/login"}
        for rule in app.url_map.iter_rules():
            if rule.rule.startswith(("/site", "/static")) or rule.rule in ("/", "/health") or rule.rule in open_admin:
                continue
            view = app.view_functions[rule.endpoint]
            self.assertEqual(view.__code__.co_qualname, "admin_required.<locals>.wrapper", rule.rule)

    def test_unknown_route_gets_error_envelope(self):
        self.assertEnvelope(self.client.get("/nope"), 404, False)

    def test_database_down_is_503_not_a_crash(self):
        self.assertEnvelope(self.client.get("/health"), 503, False)
        self.assertEnvelope(self.client.get("/site/product/get_products?page=1&page_size=500"), 503, False)
        self.assertEnvelope(self.client.get("/site/settings/get"), 503, False)

    def test_cors_allows_the_storefront(self):
        res = self.client.options("/site/product/get_products", headers={
            "Origin": "http://localhost:4200", "Access-Control-Request-Method": "GET"})
        self.assertEqual(res.headers.get("Access-Control-Allow-Origin"), "http://localhost:4200")

    def test_register_validation(self):
        body = self.assertEnvelope(self.client.post("/site/auth/register", json={"email": "bad", "password": "short"}), 400, False)
        self.assertEqual(set(body["errors"]), {"first_name", "last_name", "email", "password"})

    def test_login_without_credentials_is_401(self):
        self.assertEnvelope(self.client.post("/site/auth/login", json={}), 401, False)

    def test_newsletter_needs_a_valid_email(self):
        body = self.assertEnvelope(self.client.post("/site/newsletter/subscribe", json={"email": "x"}), 400, False)
        self.assertIn("email", body["errors"])

    def test_order_validation(self):
        self.assertEnvelope(self.client.post("/site/order/create", json={"items": []}), 400, False)
        item = {"product_id": 1, "colour": "Oat", "size": "M", "quantity": 1}
        self.assertEnvelope(self.client.post("/site/order/create", json={"items": [item], "email": "nope"}), 400, False)
        body = self.assertEnvelope(self.client.post("/site/order/create", json={
            "items": [item], "email": "a@b.co", "ship_to": {"first_name": "A"}}), 400, False)
        self.assertIn("last_name", body["errors"])
        bad_qty = {**item, "quantity": 0}
        self.assertEnvelope(self.client.post("/site/order/create", json={
            "items": [bad_qty], "email": "a@b.co",
            "ship_to": {"first_name": "A", "last_name": "B", "address": "1 St", "city": "C", "postcode": "1", "country": "D"}}), 400, False)

    def test_owner_routes_need_a_token(self):
        for method, path in (("get", "/site/basket/get_basket"), ("get", "/site/auth/me"), ("get", "/site/order/get_orders")):
            self.assertEnvelope(getattr(self.client, method)(path), 401, False)

    def test_garbage_token_is_401_without_touching_the_database(self):
        res = self.client.get("/site/basket/get_basket", headers={"Authorization": "Bearer not-a-jwt"})
        self.assertEnvelope(res, 401, False)

    def test_missing_ids_are_404_before_the_database(self):
        with mock.patch.object(AuthLib, "_resolve", return_value=(1, "00000000-0000-0000-0000-000000000000")):
            res = self.client.post("/site/basket/remove_item", json={}, headers={"Authorization": "Bearer anything"})
            self.assertEnvelope(res, 404, False)
            res = self.client.get("/site/order/get_order", headers={"Authorization": "Bearer anything"})
            self.assertEnvelope(res, 404, False)

    def test_cart_quantity_validation_for_owner(self):
        with mock.patch.object(AuthLib, "_resolve", return_value=(1, "00000000-0000-0000-0000-000000000000")):
            res = self.client.post("/site/basket/add_item", json={"product_id": 1, "colour": "Oat", "size": "M", "quantity": 0},
                                   headers={"Authorization": "Bearer anything"})
            self.assertEnvelope(res, 400, False)
            res = self.client.post("/site/basket/update_item", json={"cart_item_id": 5, "quantity": -1},
                                    headers={"Authorization": "Bearer anything"})
            self.assertEnvelope(res, 400, False)

    def test_address_required_fields(self):
        with mock.patch.object(AuthLib, "_resolve", return_value=(1, "00000000-0000-0000-0000-000000000000")):
            res = self.client.post("/site/address/create_address", json={"first_name": "A"}, headers={"Authorization": "Bearer x"})
        body = self.assertEnvelope(res, 400, False)
        self.assertEqual(set(body["errors"]), {"last_name", "address", "city", "postcode", "country"})

    ADMIN_ROW = {"first_name": "Ada", "last_name": "Admin", "role": "admin"}

    def test_admin_routes_need_a_token(self):
        for path in ("/auth/me", "/dashboard/get_dashboard", "/order/get_orders", "/product/get_products"):
            self.assertEnvelope(self.client.get(path), 401, False)

    def test_customer_account_gets_403_on_admin_routes(self):
        with mock.patch.object(AuthLib, "_resolve", return_value=(7, "00000000-0000-0000-0000-000000000000")), \
                mock.patch.object(AuthLib.db, "one", return_value={**self.ADMIN_ROW, "role": "customer"}):
            res = self.client.get("/dashboard/get_dashboard", headers={"Authorization": "Bearer x"})
        self.assertEnvelope(res, 403, False)

    def test_admin_input_is_checked_before_the_database(self):
        auth = {"Authorization": "Bearer x"}
        with mock.patch.object(AuthLib, "_resolve", return_value=(1, "00000000-0000-0000-0000-000000000000")), \
                mock.patch.object(AuthLib.db, "one", return_value=self.ADMIN_ROW):
            body = self.assertEnvelope(self.client.post("/product/create", json={"price": -1}, headers=auth), 400, False)
            self.assertTrue({"name", "price", "category_id", "sizes", "colours"} <= set(body["errors"]))
            body = self.assertEnvelope(self.client.post("/product/create", json={
                "name": "Tee", "price": 20, "discount_type": "price", "discount_amount": 30, "category_id": 1, "sizes": ["S"],
                "colours": [{"name": "Oat", "hex": "#fff", "is_main": True}, {"name": "oat", "hex": "#000000", "is_main": True}],
            }, headers=auth), 400, False)
            self.assertTrue({"discount_amount", "colours[0].hex", "colours[1].name", "colours"} <= set(body["errors"]))
            self.assertEnvelope(self.client.post("/order/change_order_status", json={"order_number": "MS-1", "status": "lost"}, headers=auth), 400, False)
            self.assertEnvelope(self.client.get("/order/get_orders?status=lost", headers=auth), 400, False)
            self.assertEnvelope(self.client.get("/order/get_orders?from=yesterday", headers=auth), 400, False)
            body = self.assertEnvelope(self.client.post("/settings/update", json={
                "store_name": "", "currency": "usd1", "free_shipping_from": -5, "shipping": {"standard": "x"}, "returns_days": 999,
            }, headers=auth), 400, False)
            self.assertTrue({"store_name", "free_shipping_from", "shipping.standard", "shipping.express", "returns_days"}
                            <= set(body["errors"]))
            self.assertEnvelope(self.client.post("/customer/change_role", json={"customer_id": 1, "role": "owner"}, headers=auth), 400, False)

    def test_final_price(self):
        from decimal import Decimal
        from utils.price_util import final_price
        self.assertEqual(final_price(60, "price", 10), Decimal("50.00"))
        self.assertEqual(final_price(60, "percentage", 10), Decimal("54.00"))
        self.assertEqual(final_price(Decimal("19.99"), "percentage", 15), Decimal("16.99"))
        self.assertEqual(final_price(60, None, None), Decimal("60.00"))

    def test_token_round_trip_is_signed_and_checked(self):
        import jwt
        token = jwt.encode({"sub": "1", "jti": "00000000-0000-0000-0000-000000000000", "iss": "maison-api", "exp": 9999999999},
                           "wrong-secret-" + "y" * 40, algorithm="HS256")
        res = self.client.get("/site/auth/me", headers={"Authorization": f"Bearer {token}"})
        self.assertEnvelope(res, 401, False)


if __name__ == "__main__":
    unittest.main()
