import os
import sys
import unittest
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
CONN = os.getenv("TEST_DB_CONNECTION_STRING", "")

if CONN:
    os.environ["DB_CONNECTION_STRING"] = CONN
    os.environ.setdefault("JWT_SECRET", "integration-test-secret-" + "q" * 40)
    import extensions  # noqa: E402
    extensions.config.DB_CONNECTION_STRING = CONN
    extensions.config.JWT_SECRET = os.environ["JWT_SECRET"]
    from app import app  # noqa: E402
    from database import db  # noqa: E402

PASSWORD = "correct-horse-9"


@unittest.skipUnless(CONN, "TEST_DB_CONNECTION_STRING is not set")
class SqlServerFlow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        extensions.config.DB_CONNECTION_STRING = CONN
        cls.client = app.test_client()
        with app.app_context():
            cls.stock_before = {r["variant_id"]: r["stock"] for r in db.all("SELECT id AS variant_id, stock FROM dbo.ProductVariants")}

    @classmethod
    def tearDownClass(cls):
        with app.app_context():
            with db.transaction():
                for vid, stock in cls.stock_before.items():
                    db.execute("UPDATE dbo.ProductVariants SET stock = ? WHERE id = ? AND stock <> ?", stock, vid, stock)

    def call(self, method, path, json=None, token=None, code=200):
        headers = {"Authorization": f"Bearer {token}"} if token else {}
        res = getattr(self.client, method)(path, json=json, headers=headers)
        body = res.get_json()
        self.assertEqual(res.status_code, code, f"{method.upper()} {path}: {body}")
        self.assertIs(body["status"], code < 400)
        return body

    def register(self, **extra):
        email = f"test-{uuid.uuid4().hex[:10]}@example.com"
        body = self.call("post", "/site/auth/register", {"first_name": "Ada", "last_name": "Test", "email": email,
                                                    "password": PASSWORD, "newsletter": False, **extra}, code=201)
        return body["data"]["user"]["id"], body["data"]["token"], email

    @staticmethod
    def stock(variant_sku):
        with app.app_context():
            return db.scalar("SELECT stock FROM dbo.ProductVariants WHERE sku = ?", variant_sku)

    def test_catalogue(self):
        page = self.call("get", "/site/product/get_products?page=1&page_size=500")["data"]
        self.assertEqual(page["total"], 18)
        self.assertEqual([p["id"] for p in page["items"]], list(range(1, 19)))
        p1 = page["items"][0]
        self.assertEqual(p1["colour"], {"name": "Oat", "hex": "#d9cbb3"})
        self.assertEqual(p1["sizes"], ["XS", "S", "M", "L", "XL"])
        self.assertEqual(p1["sold_out"], ["XS"])
        charcoal = p1["variants"][0]
        self.assertEqual({k: charcoal[k] for k in ("name", "hex", "sold_out", "few_left")},
                         {"name": "Charcoal", "hex": "#4a4846", "sold_out": ["XS", "XL"], "few_left": {}})
        self.assertEqual([(i["src"], i["fit_to_box"]) for i in charcoal["images"]], [("images/single-image-2.jpg", False)])
        self.assertEqual([i["src"] for i in p1["variants"][1]["images"]], ["images/cat-sm-item2.jpg"])
        knit_black = next(v for v in page["items"][12]["variants"] if v["name"] == "Black")
        self.assertEqual([(i["src"], i["fit_to_box"]) for i in knit_black["images"]], [("images/insta-item1.jpg", True)])
        self.assertEqual(p1["few_left"], {"S": 2})
        self.assertTrue(p1["is_new"])
        self.assertEqual(p1["collections"], [1])
        self.assertEqual(p1["reviews"][0]["date"], "2026-10-21")
        self.assertEqual(p1["rating"], 4.5)
        self.assertIsInstance(p1["price"], (int, float))
        trench = self.call("get", "/site/product/get_product?product_id=14")["data"]
        self.assertEqual(trench["variants"][0]["price"], 275)
        self.assertEqual(trench["variants"][0]["sold_out"], ["XS", "S"])
        sale = self.call("get", "/site/product/get_product?product_id=6")["data"]
        self.assertEqual((sale["price"], sale["discount_type"], sale["discount_amount"], sale["final_price"]), (250, "price", 51, 199))
        pct = self.call("get", "/site/product/get_product?product_id=16")["data"]
        self.assertEqual((pct["price"], pct["discount_type"], pct["final_price"]), (300, "percentage", 240))
        self.assertIsNone(p1["discount_type"])
        self.assertEqual(p1["final_price"], p1["price"])
        self.call("get", "/site/product/get_product?product_id=999", code=404)

        def ids(q):
            return [p["id"] for p in self.call("get", f"/site/product/get_products?{q}")["data"]["items"]]
        self.assertEqual(ids("category=5"), [7])
        self.assertTrue(all(i in ids("gender=men") for i in (4, 9, 10, 12, 18)))
        self.assertEqual(ids("q=trench"), [14])
        self.assertEqual(ids("q=wool%20blazer"), [15])
        self.assertEqual(sorted(ids("sale=true")), [6, 15, 16])
        self.assertEqual(ids("colour=Sage"), [3])
        self.assertNotIn(3, ids("colour=Sage&size=XS"))
        self.assertIn(7, ids("size=30"))
        everything = self.call("get", "/site/product/get_products?page_size=500")["data"]["items"]
        self.assertEqual(sorted(ids("min_price=150&max_price=240&page_size=500")),
                         sorted(p["id"] for p in everything if 150 <= p["final_price"] < 240))
        prices = [p["final_price"] for p in self.call("get", "/site/product/get_products?sort=price-asc&page_size=500")["data"]["items"]]
        self.assertEqual(prices, sorted(prices))
        newest = ids("sort=new")
        self.assertEqual(newest[:4], [14, 9, 1, 18])
        paged = self.call("get", "/site/product/get_products?page=2&page_size=5")["data"]
        self.assertEqual((paged["total"], len(paged["items"]), paged["items"][0]["id"]), (18, 5, 6))
        self.assertEqual(len(self.call("get", "/site/category/get_categories")["data"]), 6)
        cols = self.call("get", "/site/collection/get_collections")["data"]
        self.assertEqual(cols[0]["product_ids"], [14, 16, 1, 10, 9])
        self.assertEqual(self.call("get", "/site/collection/get_collection?collection_id=4")["data"]["hero"]["width"], 1240)
        self.call("get", "/site/collection/get_collection?collection_id=999", code=404)

    def test_accounts(self):
        uid, token, email = self.register(newsletter=True)
        self.call("post", "/site/auth/register", {"first_name": "A", "last_name": "B", "email": email.upper(), "password": PASSWORD}, code=409)
        self.call("post", "/site/auth/login", {"email": email, "password": "wrong-password"}, code=401)
        self.call("post", "/site/auth/login", {"email": "nobody@example.com", "password": PASSWORD}, code=401)
        login = self.call("post", "/site/auth/login", {"email": email.upper(), "password": PASSWORD, "remember": False})["data"]
        self.assertEqual(login["user"]["preferences"]["newsletter"], True)
        me = self.call("get", "/site/auth/me", token=login["token"])["data"]
        self.assertEqual((me["id"], me["email"], me["phone"]), (uid, email, ""))
        self.assertTrue(me["created_at"].endswith("Z"))
        self.call("post", "/site/auth/logout", {}, token=login["token"])
        self.call("get", "/site/auth/me", token=login["token"], code=401)
        self.call("get", "/site/auth/me", token=token)
        u = self.call("post", "/site/auth/update", {"first_name": " Grace ", "last_name": "Hopper", "phone": "555"}, token=token)["data"]
        self.assertEqual((u["first_name"], u["phone"]), ("Grace", "555"))
        self.call("post", "/site/auth/update", {"first_name": "", "last_name": "x"}, token=token, code=400)
        u = self.call("post", "/site/auth/update_preferences", {"newsletter": False, "sizes": {"letter": "M", "waist": ""}}, token=token)["data"]
        self.assertEqual(u["preferences"], {"newsletter": False, "sizes": {"letter": "M"}})
        self.call("post", "/site/newsletter/subscribe", {"email": email}, code=201)
        self.call("post", "/site/newsletter/subscribe", {"email": email}, code=201)
        self.assertTrue(self.call("get", "/site/auth/me", token=token)["data"]["preferences"]["newsletter"])
        other, other_token, _ = self.register()
        self.assertEqual(self.call("get", "/site/auth/me", token=other_token)["data"]["id"], other)

    def test_bag(self):
        uid, token, _ = self.register()
        cart = self.call("post", "/site/basket/add_item", {"product_id": 1, "colour": "Oat", "size": "M", "quantity": 2}, token=token, code=201)["data"]
        line = cart["items"][0]
        self.assertEqual((line["unit_price"], line["line_total"], line["available"]), (89, 178, True))
        cart = self.call("post", "/site/basket/add_item", {"product_id": 1, "colour": "Oat", "size": "M", "quantity": 9}, token=token)["data"]
        self.assertEqual(cart["items"][0]["quantity"], 10)
        self.call("post", "/site/basket/add_item", {"product_id": 1, "colour": "Oat", "size": "XS", "quantity": 1}, token=token, code=409)
        self.call("post", "/site/basket/add_item", {"product_id": 1, "colour": "Red", "size": "M", "quantity": 1}, token=token, code=400)
        self.call("post", "/site/basket/add_item", {"product_id": 1, "colour": "Oat", "size": "30", "quantity": 1}, token=token, code=400)
        self.call("post", "/site/basket/add_item", {"product_id": 999, "colour": "Oat", "size": "M", "quantity": 1}, token=token, code=404)
        cart = self.call("post", "/site/basket/add_item", {"product_id": 1, "colour": "Charcoal", "size": "M", "quantity": 1}, token=token, code=201)["data"]
        first, second = cart["items"][0]["cart_item_id"], cart["items"][1]["cart_item_id"]
        cart = self.call("post", "/site/basket/update_item", {"cart_item_id": first, "quantity": 3}, token=token)["data"]
        cart = self.call("post", "/site/basket/update_item", {"cart_item_id": first, "colour": "Charcoal"}, token=token)["data"]
        self.assertEqual([(i["cart_item_id"], i["colour"], i["quantity"]) for i in cart["items"]], [(first, "Charcoal", 4)])
        self.call("post", "/site/basket/update_item", {"cart_item_id": first, "size": "XL"}, token=token, code=409)
        self.call("post", "/site/basket/update_item", {"cart_item_id": first, "quantity": 0}, token=token, code=400)
        cart = self.call("post", "/site/basket/add_item", {"product_id": 14, "colour": "Black", "size": "M", "quantity": 1}, token=token, code=201)["data"]
        self.assertEqual(cart["items"][1]["unit_price"], 275)
        self.assertEqual((cart["item_count"], cart["subtotal"]), (5, 4 * 89 + 275))
        cart = self.call("post", "/site/basket/remove_item", {"cart_item_id": first}, token=token)["data"]
        self.call("post", "/site/basket/remove_item", {"cart_item_id": first}, token=token, code=404)
        self.call("post", "/site/basket/remove_item", {"cart_item_id": second}, token=token, code=404)
        cart = self.call("post", "/site/basket/merge", {"items": [
            {"product_id": 14, "colour": "Black", "size": "M", "quantity": 2},
            {"product_id": 1, "colour": "Oat", "size": "XS", "quantity": 1},
            {"product_id": 999, "colour": "x", "size": "y", "quantity": 1},
            {"product_id": 4, "colour": "White", "size": "L", "quantity": 1},
        ]}, token=token)["data"]
        self.assertEqual([(i["product_id"], i["quantity"]) for i in cart["items"]], [(14, 3), (4, 1)])
        with app.app_context():
            with db.transaction():
                db.execute("UPDATE dbo.ProductVariants SET stock = 0 WHERE sku = 'MS-004-WHITE-L'")
        cart = self.call("get", "/site/basket/get_basket", token=token)["data"]
        self.assertFalse(cart["items"][1]["available"])
        self.assertEqual(self.call("post", "/site/basket/clear", token=token)["data"], {"items": [], "item_count": 0, "subtotal": 0})
        _, other_token, _ = self.register()
        self.assertEqual(self.call("get", "/site/basket/get_basket", token=other_token)["data"]["items"], [])
        self.call("get", "/site/basket/get_basket", code=401)

    def test_wishlist(self):
        uid, token, _ = self.register()
        self.call("post", "/site/wishlist/add_item", {"product_id": 3}, token=token)
        w = self.call("post", "/site/wishlist/add_item", {"product_id": 5}, token=token)["data"]
        self.assertEqual([i["product_id"] for i in w["items"]], [5, 3])
        self.call("post", "/site/wishlist/add_item", {"product_id": 999}, token=token, code=404)
        w = self.call("post", "/site/wishlist/merge", {"product_ids": [3, 7, 999, "x"]}, token=token)["data"]
        self.assertEqual(sorted(i["product_id"] for i in w["items"]), [3, 5, 7])
        w = self.call("post", "/site/wishlist/remove_item", {"product_id": 3}, token=token)["data"]
        self.call("post", "/site/wishlist/remove_item", {"product_id": 3}, token=token)
        self.assertEqual(sorted(i["product_id"] for i in w["items"]), [5, 7])

    def test_addresses(self):
        uid, token, _ = self.register()
        home = {"first_name": "Ada", "last_name": "Test", "address": "1 Main St", "city": "Izmir", "postcode": "35000", "country": "Turkey"}
        rows = self.call("post", "/site/address/create_address", home, token=token, code=201)["data"]
        self.assertEqual((rows[0]["label"], rows[0]["is_default"]), ("Izmir", True))
        rows = self.call("post", "/site/address/create_address", {**home, "label": "Studio", "address": "2 Side St", "is_default": True}, token=token, code=201)["data"]
        self.assertEqual([a["is_default"] for a in rows], [False, True])
        a1, a2 = rows[0]["id"], rows[1]["id"]
        rows = self.call("post", "/site/address/update_address", {"address_id": a1, **home, "city": "Ankara"}, token=token)["data"]
        self.assertEqual(rows[0]["city"], "Ankara")
        rows = self.call("post", "/site/address/set_default_address", {"address_id": a1}, token=token)["data"]
        self.assertEqual([a["is_default"] for a in rows], [True, False])
        rows = self.call("post", "/site/address/delete_address", {"address_id": a1}, token=token)["data"]
        self.assertEqual([(a["id"], a["is_default"]) for a in rows], [(a2, True)])
        self.call("post", "/site/address/delete_address", {"address_id": a1}, token=token, code=404)
        self.call("post", "/site/address/create_address", {"first_name": "x"}, token=token, code=400)

    def test_orders(self):
        ship = {"first_name": "Ada", "last_name": "Test", "phone": "", "address": "1 Main St", "city": "Izmir", "postcode": "35000", "country": "Turkey"}
        guest_email = f"guest-{uuid.uuid4().hex[:8]}@example.com"
        sku = "MS-004-WHITE-M"
        before = self.stock(sku)
        guest = self.call("post", "/site/order/create", {"email": guest_email, "delivery": "standard", "ship_to": ship,
                                              "items": [{"product_id": 4, "colour": "White", "size": "M", "quantity": 2}]}, code=201)["data"]
        self.assertRegex(guest["number"], r"^MS-[A-Z0-9]{7}$")
        self.assertEqual((guest["status"], guest["lines"][0]["sku"]), ("pending", sku))
        self.assertEqual((guest["user_id"], guest["subtotal"], guest["shipping"], guest["total"]), (None, 64, 8, 72))
        self.assertEqual(self.stock(sku), before - 2)

        body = self.call("post", "/site/auth/register", {"first_name": "Ada", "last_name": "Test", "email": guest_email, "password": PASSWORD}, code=201)["data"]
        uid, token = body["user"]["id"], body["token"]
        history = self.call("get", "/site/order/get_orders", token=token)["data"]
        self.assertEqual([o["number"] for o in history], [guest["number"]])

        self.call("post", "/site/basket/add_item", {"product_id": 14, "colour": "Black", "size": "M", "quantity": 1}, token=token, code=201)
        order = self.call("post", "/site/order/create", {"email": guest_email, "delivery": "express", "ship_to": ship, "save_address": True,
                                              "items": [{"product_id": 14, "colour": "Black", "size": "M", "quantity": 1, "unit_price": 1}]}, token=token, code=201)["data"]
        self.assertEqual((order["user_id"], order["lines"][0]["unit_price"], order["shipping"], order["total"]), (uid, 275, 18, 293))
        self.assertEqual(order["lines"][0]["image"], "images/banner-image-1.jpg")
        self.assertEqual(self.call("get", "/site/basket/get_basket", token=token)["data"]["items"], [])
        self.assertEqual(len(self.call("get", "/site/address/get_addresses", token=token)["data"]), 1)
        free = self.call("post", "/site/order/create", {"email": guest_email, "delivery": "standard", "ship_to": ship, "save_address": True,
                                             "items": [{"product_id": 16, "colour": "Camel", "size": "M", "quantity": 1}]}, token=token, code=201)["data"]
        self.assertEqual(free["shipping"], 0)
        self.assertEqual(len(self.call("get", "/site/address/get_addresses", token=token)["data"]), 1)
        history = self.call("get", "/site/order/get_orders", token=token)["data"]
        self.assertEqual(history[0]["number"], free["number"])
        self.assertEqual(self.call("get", f"/site/order/get_order?order_number={order['number']}", token=token)["data"]["ship_to"]["city"], "Izmir")
        self.call("get", "/site/order/get_order?order_number=MS-NOPE000", token=token, code=404)

        with app.app_context():
            with db.transaction():
                db.execute("UPDATE dbo.ProductVariants SET stock = 1 WHERE sku = 'MS-010-MOSS-L'")
        bad = self.call("post", "/site/order/create", {"email": guest_email, "delivery": "standard", "ship_to": ship, "items": [
            {"product_id": 4, "colour": "White", "size": "M", "quantity": 1},
            {"product_id": 10, "colour": "Moss", "size": "L", "quantity": 2}]}, code=409)
        self.assertIn("Only 1 left", bad["message"])
        self.assertEqual(self.stock(sku), before - 2)
        self.call("post", "/site/order/create", {"email": guest_email, "delivery": "standard", "ship_to": ship, "items": [
            {"product_id": 1, "colour": "Oat", "size": "XS", "quantity": 1}]}, code=409)
        _, other_token, _ = self.register()
        self.assertEqual(self.call("get", "/site/order/get_orders", token=other_token)["data"], [])

    SHIP = {"first_name": "Ada", "last_name": "Test", "address": "1 Main St", "city": "Izmir", "postcode": "35000", "country": "Turkey"}

    def admin(self):
        uid, token, email = self.register()
        with app.app_context():
            with db.transaction():
                db.execute("UPDATE dbo.Users SET role = N'admin' WHERE id = ?", uid)
        return uid, token, email

    def guest_order(self, items, delivery="standard"):
        return self.call("post", "/site/order/create", {"email": f"guest-{uuid.uuid4().hex[:8]}@example.com", "delivery": delivery,
                                             "ship_to": self.SHIP, "items": items}, code=201)["data"]

    def test_admin_login(self):
        _, _, customer = self.register()
        self.call("post", "/auth/login", {"email": customer, "password": PASSWORD}, code=403)
        self.call("post", "/auth/login", {"email": customer, "password": "wrong-password"}, code=401)
        uid, _, email = self.admin()
        body = self.call("post", "/auth/login", {"email": email, "password": PASSWORD})["data"]
        self.assertEqual(self.call("get", "/auth/me", token=body["token"])["data"]["id"], uid)
        self.call("post", "/auth/logout", token=body["token"])
        self.call("get", "/auth/me", token=body["token"], code=401)

    def test_admin_access(self):
        uid, token, _ = self.register()
        self.assertEqual(self.call("get", "/site/auth/me", token=token)["data"]["role"], "customer")
        self.call("get", "/auth/me", token=token, code=403)
        self.call("get", "/order/get_orders", token=token, code=403)
        aid, admin, _ = self.admin()
        self.assertEqual(self.call("get", "/auth/me", token=admin)["data"]["role"], "admin")
        self.call("post", "/customer/change_role", {"customer_id": uid, "role": "admin"}, token=admin)
        self.call("get", "/auth/me", token=token)
        self.call("post", "/customer/change_role", {"customer_id": uid, "role": "customer"}, token=admin)
        self.call("get", "/auth/me", token=token, code=403)
        self.call("post", "/customer/change_role", {"customer_id": aid, "role": "customer"}, token=admin, code=409)
        self.call("post", "/customer/change_role", {"customer_id": 999999, "role": "admin"}, token=admin, code=404)
        self.call("post", "/site/auth/logout", token=admin)
        self.call("get", "/auth/me", token=admin, code=401)

    def test_admin_order_statuses(self):
        _, admin, _ = self.admin()
        sku = "MS-004-WHITE-M"
        before = self.stock(sku)
        order = self.guest_order([{"product_id": 4, "colour": "White", "size": "M", "quantity": 2}])
        self.assertEqual(self.stock(sku), before - 2)
        found = self.call("get", f"/order/get_orders?q={order['number']}", token=admin)["data"]
        self.assertEqual([(o["number"], o["status"], o["item_count"]) for o in found["items"]], [(order["number"], "pending", 2)])
        self.assertEqual(found["status_counts"]["pending"], 1)
        detail = self.call("get", f"/order/get_order?order_number={order['number']}", token=admin)["data"]
        self.assertEqual([(h["status"], h["note"], h["changed_by"]) for h in detail["history"]], [("pending", "Order placed", None)])
        self.assertEqual(detail["allowed_statuses"], ["processing", "shipped", "cancelled"])
        self.assertEqual(detail["lines"][0]["sku"], sku)

        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "delivered"}, token=admin, code=409)
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "pending"}, token=admin, code=409)
        moved = self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "processing", "note": "Packed"}, token=admin)["data"]
        self.assertEqual((moved["status"], moved["history"][-1]["note"], moved["history"][-1]["changed_by"]),
                         ("processing", "Packed", "Ada Test"))
        self.assertEqual(self.stock(sku), before - 2)
        cancelled = self.call("post", "/order/change_order_status", {"order_number": order['number'].lower(), "status": "cancelled"}, token=admin)["data"]
        self.assertEqual((cancelled["status"], cancelled["allowed_statuses"], len(cancelled["history"])), ("cancelled", [], 3))
        self.assertEqual(self.stock(sku), before)
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "processing"}, token=admin, code=409)
        self.assertEqual(self.stock(sku), before)

        sent = self.guest_order([{"product_id": 4, "colour": "White", "size": "M", "quantity": 1}])
        self.call("post", "/order/change_order_status", {"order_number": sent['number'], "status": "shipped"}, token=admin)
        self.call("post", "/order/change_order_status", {"order_number": sent['number'], "status": "processing"}, token=admin, code=409)
        self.call("post", "/order/change_order_status", {"order_number": sent['number'], "status": "delivered"}, token=admin)
        self.call("post", "/order/change_order_status", {"order_number": sent['number'], "status": "cancelled"}, token=admin, code=409)
        self.assertEqual(self.stock(sku), before - 1)
        listed = self.call("get", f"/order/get_orders?status=cancelled&q={order['number']}", token=admin)["data"]["items"]
        self.assertEqual([o["number"] for o in listed], [order["number"]])
        self.assertEqual(self.call("get", f"/order/get_orders?status=delivered&q={order['number']}", token=admin)["data"]["items"], [])
        today = self.call("get", "/order/get_orders?from=2000-01-01&to=2999-12-31&limit=1", token=admin)["data"]
        self.assertEqual(len(today["items"]), 1)
        self.assertGreaterEqual(today["total"], 2)
        self.call("get", "/order/get_order?order_number=MS-NOPE000", token=admin, code=404)

    def test_admin_products(self):
        _, admin, _ = self.admin()
        tag = uuid.uuid4().hex[:6]
        cat = self.call("post", "/category/create", {"name": f"Test Knits {tag}", "blurb": "Test"}, token=admin, code=201)["data"]
        self.assertEqual((cat["name"], cat["product_count"]), (f"Test Knits {tag}", 0))
        self.assertNotIn("name_tag", cat)
        body = {
            "name": f"Test Tee {tag}", "category_id": cat["id"], "gender": "unisex", "price": 50, "discount_type": "price", "discount_amount": 10,
            "sizes": ["S", "M"], "description": "A test tee.", "is_new": True,
            "colours": [{"name": "Ink", "hex": "#112233", "is_main": True}, {"name": "Sand", "hex": "#ccbbaa", "price_override": 45}],
            "images": [{"url": "images/test.jpg", "alt": "Test"}], "details": ["Cotton"], "collection_ids": [1],
            "variants": [{"colour": "Ink", "size": "M", "stock": 5}, {"colour": "Sand", "size": "M", "stock": 3}],
        }
        p = self.call("post", "/product/create", body, token=admin, code=201)["data"]
        pid = p["id"]
        try:
            self.assertEqual((p["final_price"], p["discount_type"]), (40, "price"))
            self.call("post", "/product/create", {**body, "discount_amount": 50}, token=admin, code=400)
            self.call("post", "/product/create", {**body, "discount_type": "percentage", "discount_amount": 100}, token=admin, code=400)
            self.call("post", "/product/create", {**body, "discount_type": "half"}, token=admin, code=400)
            self.assertEqual([(v["colour"], v["size"], v["stock"], v["sku"]) for v in p["variants"]], [
                ("Ink", "S", 0, f"MS-{pid:03d}-INK-S"), ("Ink", "M", 5, f"MS-{pid:03d}-INK-M"),
                ("Sand", "S", 0, f"MS-{pid:03d}-SAND-S"), ("Sand", "M", 3, f"MS-{pid:03d}-SAND-M")])
            self.assertEqual((p["images"][0]["width"], p["collection_ids"], p["total_stock"]), (1200, [1], 8))
            shop = self.call("get", f"/site/product/get_product?product_id={pid}")["data"]
            self.assertEqual((shop["colour"]["name"], shop["sold_out"], shop["variants"][0]["price"],
                              shop["variants"][0]["final_price"], shop["final_price"]), ("Ink", ["S"], 45, 35, 40))
            self.assertIn(pid, self.call("get", "/site/collection/get_collection?collection_id=1")["data"]["product_ids"])
            self.call("post", "/category/delete", {"category_id": cat['id']}, token=admin, code=409)

            uid, token, email = self.register()
            self.call("post", "/site/basket/add_item", {"product_id": pid, "colour": "Sand", "size": "S", "quantity": 1}, token=token, code=409)
            order = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": self.SHIP,
                                                  "items": [{"product_id": pid, "colour": "Sand", "size": "M", "quantity": 1}]}, token=token, code=201)["data"]
            self.assertEqual(order["lines"][0]["unit_price"], 35)
            self.call("post", "/site/basket/add_item", {"product_id": pid, "colour": "Ink", "size": "M", "quantity": 1}, token=token, code=201)
            self.call("post", "/site/basket/add_item", {"product_id": pid, "colour": "Sand", "size": "M", "quantity": 1}, token=token, code=201)

            ink = next(c for c in p["colours"] if c["name"] == "Ink")
            ink_m = next(v for v in p["variants"] if v["colour"] == "Ink" and v["size"] == "M")
            edit = {**body, "sizes": ["M", "L"], "collection_ids": [], "discount_type": None, "discount_amount": None,
                    "colours": [{"id": ink["id"], "name": "Navy", "hex": "#001F3F"}, {"name": "Moss", "hex": "#4b5d3a", "is_main": True}],
                    "variants": [{"colour": "moss", "size": "L", "stock": 7, "sku": f"TEST-{tag}-MOSS-L"}]}
            p = self.call("post", "/product/update", {**edit, "product_id": pid}, token=admin)["data"]
            self.assertEqual([(v["colour"], v["size"], v["stock"]) for v in p["variants"]],
                             [("Navy", "M", 5), ("Navy", "L", 0), ("Moss", "M", 0), ("Moss", "L", 7)])
            navy_m = p["variants"][0]
            self.assertEqual((navy_m["id"], navy_m["sku"]), (ink_m["id"], ink_m["sku"]))
            self.assertEqual(p["variants"][3]["sku"], f"TEST-{tag}-MOSS-L".upper())
            self.assertEqual(([c["name"] for c in p["colours"] if c["is_main"]], p["discount_type"], p["collection_ids"]),
                             (["Moss"], None, []))
            bag = self.call("get", "/site/basket/get_basket", token=token)["data"]["items"]
            self.assertEqual([(i["colour"], i["size"]) for i in bag], [("Navy", "M")])
            kept = self.call("get", f"/order/get_order?order_number={order['number']}", token=admin)["data"]
            self.assertEqual((kept["lines"][0]["colour"], kept["lines"][0]["variant_id"]), ("Sand", None))
            self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "cancelled"}, token=admin)

            v = self.call("post", "/product/update_variant", {"variant_id": navy_m['id'], "stock": 9, "sku": f"test-{tag}-navy-m"}, token=admin)["data"]
            self.assertEqual((v["stock"], v["sku"]), (9, f"TEST-{tag}-NAVY-M".upper()))
            self.call("post", "/product/update_variant", {"variant_id": navy_m['id'], "sku": "MS-001-OAT-M"}, token=admin, code=409)
            self.call("post", "/product/update_variant", {"variant_id": navy_m['id'], "stock": -1}, token=admin, code=400)
            self.call("post", "/product/update_variant", {"variant_id": 99999999, "stock": 1}, token=admin, code=404)

            found = self.call("get", f"/product/get_products?q=tee%20{tag}", token=admin)["data"]
            self.assertEqual([(i["id"], i["stock"], i["out_of_stock"]) for i in found["items"]], [(pid, 16, 2)])
            self.assertIn(pid, [i["id"] for i in self.call("get", f"/product/get_products?stock=out&category={cat['id']}", token=admin)["data"]["items"]])
            self.call("post", "/product/hide_or_show", {"product_id": pid, "is_active": False}, token=admin)
            self.call("get", f"/site/product/get_product?product_id={pid}", code=404)
            self.assertEqual([i["id"] for i in self.call("get", f"/product/get_products?active=false&q={tag}", token=admin)["data"]["items"]], [pid])
            self.call("post", "/product/hide_or_show", {"product_id": pid, "is_active": True}, token=admin)
            self.call("get", f"/site/product/get_product?product_id={pid}")

            col = self.call("post", "/collection/create", {"name": f"Test Edit {tag}", "story": ["One.", "Two."], "notify": False,
                                                           "hero": {"src": "images/hero.jpg", "alt": "Hero"}, "product_ids": [pid, 1]}, token=admin, code=201)["data"]
            self.assertEqual((col["product_ids"], col["story"], col["hero"]["width"]), ([pid, 1], ["One.", "Two."], 1600))
            self.assertEqual(self.call("get", f"/site/collection/get_collection?collection_id={col['id']}")["data"]["product_ids"], [pid, 1])
            col = self.call("post", "/collection/update", {"collection_id": col['id'], "name": f"Test Edit {tag}",
                                                                        "hero": col["hero"], "product_ids": [1]}, token=admin)["data"]
            self.assertEqual((col["product_ids"], col["story"]), ([1], []))
            self.call("post", "/collection/update", {"collection_id": col['id'], "name": "x", "hero": col["hero"], "product_ids": [99999]}, token=admin, code=400)
            self.call("post", "/collection/delete", {"collection_id": col['id']}, token=admin)
            self.call("get", f"/site/collection/get_collection?collection_id={col['id']}", code=404)
        finally:
            gone = self.client.post("/product/delete", json={"product_id": pid}, headers={"Authorization": f"Bearer {admin}"})
            self.client.post("/category/delete", json={"category_id": cat['id']}, headers={"Authorization": f"Bearer {admin}"})
        self.assertEqual(gone.status_code, 200, gone.get_json())
        self.call("get", f"/product/get_product?product_id={pid}", token=admin, code=404)
        self.call("post", "/product/delete", {"product_id": pid}, token=admin, code=404)
        self.assertEqual(self.call("get", f"/order/get_order?order_number={order['number']}", token=admin)["data"]["lines"][0]["product_id"], None)
        self.assertNotIn(cat["id"], [c["id"] for c in self.call("get", "/category/get_categories", token=admin)["data"]])
        self.assertEqual(self.call("get", "/site/product/get_products?page=1&page_size=500")["data"]["total"], 18)

    def test_admin_dashboard(self):
        _, admin, _ = self.admin()
        first = self.call("get", "/dashboard/get_dashboard?days=7&low_stock=0", token=admin)["data"]
        self.assertEqual(len(first["sales_by_day"]), 7)
        self.assertGreaterEqual(first["low_stock"]["count"], 1)
        self.assertTrue(all(i["stock"] == 0 for i in first["low_stock"]["items"]))
        order = self.guest_order([{"product_id": 4, "colour": "White", "size": "M", "quantity": 1}])
        self.register()
        after = self.call("get", "/dashboard/get_dashboard?days=7&low_stock=0", token=admin)["data"]
        self.assertEqual(round(after["revenue"]["period"] - first["revenue"]["period"], 2), 40)
        self.assertEqual(after["orders"]["period"] - first["orders"]["period"], 1)
        self.assertEqual(after["orders"]["by_status"]["pending"] - first["orders"]["by_status"]["pending"], 1)
        self.assertEqual(after["customers"]["new"] - first["customers"]["new"], 1)
        self.assertEqual(round(after["sales_by_day"][-1]["revenue"] - first["sales_by_day"][-1]["revenue"], 2), 40)
        self.assertEqual(after["recent_orders"][0]["number"], order["number"])
        self.assertEqual(after["period"]["currency"], "USD")
        self.assertTrue(any(t["product_id"] == 4 for t in after["top_products"]))
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "cancelled"}, token=admin)
        last = self.call("get", "/dashboard/get_dashboard?days=7&low_stock=0", token=admin)["data"]
        self.assertEqual(round(last["revenue"]["period"] - first["revenue"]["period"], 2), 0)
        self.assertEqual(last["orders"]["by_status"]["cancelled"] - first["orders"]["by_status"]["cancelled"], 1)

    def test_admin_customers_and_settings(self):
        _, admin, _ = self.admin()
        uid, token, email = self.register()
        self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": self.SHIP, "save_address": True,
                                      "items": [{"product_id": 4, "colour": "White", "size": "M", "quantity": 1}]}, token=token, code=201)
        found = self.call("get", f"/customer/get_customers?q={email}", token=admin)["data"]
        self.assertEqual([(c["id"], c["order_count"], c["total_spent"], c["role"]) for c in found["items"]], [(uid, 1, 40, "customer")])
        self.assertEqual(self.call("get", "/customer/get_customers?role=admin&limit=100", token=admin)["data"]["items"][0]["role"], "admin")
        one = self.call("get", f"/customer/get_customer?customer_id={uid}", token=admin)["data"]
        self.assertEqual((one["user"]["email"], len(one["addresses"]), len(one["orders"]), one["stats"]["average_order"]),
                         (email, 1, 1, 40))
        self.call("get", "/customer/get_customer?customer_id=99999999", token=admin, code=404)

        settings = self.call("get", "/settings/get_settings", token=admin)["data"]
        self.assertTrue(settings["updated_at"])
        new = {"store_name": "Maison Test", "currency": "eur", "free_shipping_from": 99.5,
               "shipping": {"standard": 4, "express": 11.5}, "returns_days": 21}
        try:
            saved = self.call("post", "/settings/update", new, token=admin)["data"]
            self.assertEqual((saved["currency"], saved["shipping"]), ("EUR", {"standard": 4, "express": 11.5}))
            self.assertEqual(self.call("get", "/site/settings/get")["data"]["store_name"], "Maison Test")
            self.call("post", "/settings/update", {**new, "currency": "EURO"}, token=admin, code=400)
            self.call("post", "/site/settings/get", new, token=admin, code=405)
        finally:
            self.call("post", "/settings/update", {"store_name": "MAISON", "currency": "USD", "free_shipping_from": 150,
                                                 "shipping": {"standard": 8, "express": 18}, "returns_days": 30}, token=admin)

    def test_settings_drive_order_pricing(self):
        defaults = {"store_name": "MAISON", "currency": "USD", "free_shipping_from": 150,
                    "shipping": {"standard": 8, "express": 18}, "returns_days": 30, "low_stock_at": 3}
        self.assertEqual(self.call("get", "/site/settings/get")["data"], defaults)
        ship = {"first_name": "Ada", "last_name": "Test", "address": "1 Main St", "city": "Izmir", "postcode": "35000", "country": "Turkey"}
        item = [{"product_id": 4, "colour": "White", "size": "M", "quantity": 1}]
        email = f"settings-{uuid.uuid4().hex[:8]}@example.com"
        try:
            with app.app_context():
                with db.transaction():
                    db.execute("UPDATE dbo.StoreSettings SET currency = 'EUR', free_shipping_from = 30, "
                               "shipping_standard = 5.5, shipping_express = 12.25, returns_days = 14")
            changed = self.call("get", "/site/settings/get")["data"]
            self.assertEqual((changed["currency"], changed["free_shipping_from"], changed["shipping"], changed["returns_days"]),
                             ("EUR", 30, {"standard": 5.5, "express": 12.25}, 14))
            free = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": ship, "items": item}, code=201)["data"]
            self.assertEqual((free["shipping"], free["total"], free["currency"]), (0, 32, "EUR"))
            fast = self.call("post", "/site/order/create", {"email": email, "delivery": "express", "ship_to": ship, "items": item}, code=201)["data"]
            self.assertEqual((fast["shipping"], fast["total"]), (12.25, 44.25))
            with app.app_context():
                with db.transaction():
                    db.execute("UPDATE dbo.StoreSettings SET free_shipping_from = 100")
            paid = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": ship, "items": item}, code=201)["data"]
            self.assertEqual((paid["shipping"], paid["total"]), (5.5, 37.5))
        finally:
            with app.app_context():
                with db.transaction():
                    db.execute("UPDATE dbo.StoreSettings SET store_name = N'MAISON', currency = 'USD', free_shipping_from = 150, "
                               "shipping_standard = 8, shipping_express = 18, returns_days = 30")
        std = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": ship, "items": item}, code=201)["data"]
        self.assertEqual((std["shipping"], std["total"], std["currency"]), (8, 40, "USD"))

    def test_contact_forms_and_inbox(self):
        _, admin, _ = self.admin()
        tag = uuid.uuid4().hex[:6]
        guest = self.call("post", "/site/contact/create", {"name": "Guest Test", "email": f"guest-{tag}@example.com",
                                                "subject": f"Sizing {tag}", "message": "Does the coat run large?"}, code=201)["data"]
        self.assertEqual(guest["in_inbox"], False)
        self.call("post", "/site/contact/create", {"name": "G", "email": "not-an-email", "subject": "x", "message": "Long enough text"}, code=400)
        self.call("post", "/site/contact/create", {"name": "G", "email": f"g-{tag}@example.com", "subject": "x", "message": "short"}, code=400)
        self.call("post", "/site/contact/create", {"email": f"g-{tag}@example.com", "message": "Long enough text"}, code=400)

        uid, token, email = self.register()
        sent = self.call("post", "/site/contact/create", {"name": "Ada Test", "email": "someone-else@example.com",
                                               "subject": f"An order {tag}", "message": "Where is my parcel please?"}, token=token, code=201)["data"]
        self.assertEqual(sent["in_inbox"], True)
        mine = self.call("get", "/site/contact/get_messages", token=token)["data"]
        self.assertEqual([(m["id"], m["email"], m["status"], m["reply_count"]) for m in mine], [(sent["id"], email, "open", 0)])

        listed = self.call("get", f"/contact/get_contact_forms?q={tag}", token=admin)["data"]
        self.assertEqual({i["id"] for i in listed["items"]}, {guest["id"], sent["id"]})
        self.assertEqual(listed["status_counts"]["open"], 2)
        self.assertEqual([i["id"] for i in self.call("get", f"/contact/get_contact_forms?q={tag}&who=guests", token=admin)["data"]["items"]],
                         [guest["id"]])
        self.call("get", "/contact/get_contact_forms?status=nope", token=admin, code=400)
        self.call("get", "/contact/get_contact_forms", token=token, code=403)

        self.assertEqual(self.call("get", "/site/notification/get_unread_count", token=token)["data"]["count"], 0)
        replied = self.call("post", "/contact/reply", {"contact_form_id": sent['id'], "message": "It left us this morning."}, token=admin, code=201)
        self.assertIn("inbox", replied["message"])
        self.assertEqual((replied["data"]["status"], [m["from_staff"] for m in replied["data"]["messages"]]),
                         ("answered", [False, True]))
        inbox = self.call("get", "/site/notification/get_notifications", token=token)["data"]
        self.assertEqual(inbox["unread_count"], 1)
        note = inbox["items"][0]
        self.assertEqual((note["type"], note["link"], note["is_read"]),
                         ("ticket_reply", f"/account/inbox/messages/{sent['id']}", False))
        guest_reply = self.call("post", "/contact/reply", {"contact_form_id": guest['id'], "message": "It fits true to size."}, token=admin, code=201)
        self.assertIn("email them", guest_reply["message"])

        thread = self.call("get", f"/site/contact/get_message?message_id={sent['id']}", token=token)["data"]
        self.assertEqual([m["body"] for m in thread["messages"]], ["Where is my parcel please?", "It left us this morning."])
        again = self.call("post", "/site/contact/reply", {"message_id": sent['id'], "message": "Thanks, got the tracking."}, token=token, code=201)["data"]
        self.assertEqual((again["status"], len(again["messages"])), ("open", 3))
        _, other_token, _ = self.register()
        self.call("get", f"/site/contact/get_message?message_id={sent['id']}", token=other_token, code=404)

        marked = self.call("post", "/site/notification/set_read", {"notification_id": note['id'], "is_read": True}, token=token)["data"]
        self.assertTrue(marked["is_read"])
        self.call("post", "/site/notification/set_read", {"notification_id": note['id'], "is_read": False}, token=token)
        self.assertEqual(self.call("get", "/site/notification/get_notifications?unread=true", token=token)["data"]["total"], 1)
        self.assertEqual(self.call("post", "/site/notification/read_all", {}, token=token)["data"]["unread_count"], 0)
        self.call("post", "/site/notification/set_read", {"notification_id": note['id'], "is_read": True}, token=other_token, code=404)

        self.call("post", "/contact/change_status", {"contact_form_id": sent['id'], "status": "closed"}, token=admin)
        self.call("post", "/site/contact/reply", {"message_id": sent['id'], "message": "One more question here."}, token=token, code=409)
        self.call("post", "/contact/delete", {"contact_form_id": guest['id']}, token=admin)
        self.call("get", f"/contact/get_contact_form?contact_form_id={guest['id']}", token=admin, code=404)
        self.call("post", "/contact/delete", {"contact_form_id": sent['id']}, token=admin)
        left = self.call("get", "/site/notification/get_notifications?type=ticket_reply", token=token)["data"]
        self.assertEqual(left["total"], 0)

    def test_order_status_notifications(self):
        _, admin, _ = self.admin()
        uid, token, email = self.register()
        order = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": self.SHIP,
                                              "items": [{"product_id": 4, "colour": "White", "size": "M", "quantity": 1}]}, token=token, code=201)["data"]
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "shipped", "note": "Tracking 123"}, token=admin)
        items = self.call("get", "/site/notification/get_notifications?type=order_status", token=token)["data"]["items"]
        self.assertEqual([(n["title"], n["body"], n["link"]) for n in items],
                         [(f"Order {order['number']} is on its way", "Tracking 123", f"/account/orders/{order['number']}")])
        self.call("get", "/site/notification/get_notifications?type=nope", token=token, code=400)
        guest = self.guest_order([{"product_id": 4, "colour": "White", "size": "M", "quantity": 1}])
        self.call("post", "/order/change_order_status", {"order_number": guest['number'], "status": "cancelled"}, token=admin)
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "delivered"}, token=admin)
        self.assertEqual(self.call("get", "/site/notification/get_unread_count", token=token)["data"]["count"], 2)
        mine = self.call("get", f"/site/order/get_order?order_number={order['number']}", token=token)["data"]
        self.assertEqual([(h["status"], h["note"]) for h in mine["history"]],
                         [("pending", "Order placed"), ("shipped", "Tracking 123"), ("delivered", "")])
        self.assertNotIn("changed_by", mine["history"][1])
        self.assertTrue(mine["status_changed_at"])
        listed = self.call("get", "/site/order/get_orders", token=token)["data"]
        self.assertEqual(len(listed[0]["history"]), 3)

    def test_fit_to_box(self):
        _, admin, _ = self.admin()
        tag = uuid.uuid4().hex[:6]
        body = {
            "name": f"Fit Tee {tag}", "category_id": 2, "price": 40, "sizes": ["M"],
            "colours": [{"name": "Ink", "hex": "#112233", "is_main": True}, {"name": "Sand", "hex": "#ccbbaa"}],
            "images": [{"url": "images/fit-shared.jpg", "fit_to_box": True}, {"url": "images/fit-sand.jpg", "colour": "Sand"}],
            "variants": [{"colour": "Sand", "size": "M", "stock": 2}],
        }
        bad = self.call("post", "/product/create", {**body, "images": [{"url": "images/x.jpg", "fit_to_box": "maybe"}]}, token=admin, code=400)
        self.assertIn("images[0].fit_to_box", bad["errors"])
        p = self.call("post", "/product/create", body, token=admin, code=201)["data"]
        col = None
        try:
            self.assertEqual([i["fit_to_box"] for i in p["images"]], [True, False])
            listed = self.call("get", f"/product/get_products?q=fit%20tee%20{tag}", token=admin)["data"]["items"]
            self.assertTrue(listed[0]["image_fit_to_box"])
            shop = self.call("get", f"/site/product/get_product?product_id={p['id']}")["data"]
            self.assertEqual([i["fit_to_box"] for i in shop["images"]], [True])
            sand = next(v for v in shop["variants"] if v["name"] == "Sand")
            self.assertEqual([i["fit_to_box"] for i in sand["images"]], [False])
            order = self.guest_order([{"product_id": p["id"], "colour": "Sand", "size": "M", "quantity": 1}])
            self.assertFalse(order["lines"][0]["image_fit_to_box"])
            flipped = {**body, "images": [{"url": "images/fit-shared.jpg"}, {"url": "images/fit-sand.jpg", "colour": "Sand",
                                                                              "fit_to_box": True}]}
            p = self.call("post", "/product/update", {**flipped, "product_id": p['id']}, token=admin)["data"]
            self.assertEqual([i["fit_to_box"] for i in p["images"]], [False, True])
            hero = {"src": "images/fit-hero.jpg", "fit_to_box": True}
            col = self.call("post", "/collection/create", {"name": f"Fit {tag}", "hero": hero, "product_ids": [p["id"]],
                                                           "notify": False}, token=admin, code=201)["data"]
            self.assertTrue(col["hero"]["fit_to_box"])
            self.assertTrue(self.call("get", f"/site/collection/get_collection?collection_id={col['id']}")["data"]["hero"]["fit_to_box"])
            col = self.call("post", "/collection/update", {"collection_id": col['id'], "name": f"Fit {tag}", "hero": {**hero, "fit_to_box": False},
                                                                        "product_ids": [p["id"]]}, token=admin)["data"]
            self.assertFalse(col["hero"]["fit_to_box"])
        finally:
            if col:
                self.client.post("/collection/delete", json={"collection_id": col['id']}, headers={"Authorization": f"Bearer {admin}"})
            self.client.post("/product/delete", json={"product_id": p['id']}, headers={"Authorization": f"Bearer {admin}"})

    def test_collection_drop(self):
        _, admin, _ = self.admin()
        uid, token, _ = self.register()
        tag = uuid.uuid4().hex[:6]
        hero = {"src": "images/hero.jpg", "alt": "Hero"}
        draft = self.call("post", "/collection/create", {"name": f"Drop {tag}", "hero": hero, "product_ids": [1],
                                                         "is_published": False}, token=admin, code=201)["data"]
        try:
            self.assertEqual((draft["is_published"], draft["published_at"]), (False, None))
            self.call("get", f"/site/collection/get_collection?collection_id={draft['id']}", code=404)
            self.assertNotIn(draft["id"], [c["id"] for c in self.call("get", "/site/collection/get_collections")["data"]])
            self.assertEqual(self.call("get", "/site/notification/get_notifications?type=collection_drop", token=token)["data"]["total"], 0)
            live = self.call("post", "/collection/update", {"collection_id": draft['id'], "name": f"Drop {tag}", "hero": hero,
                                                                           "kicker": "Just in", "product_ids": [1], "is_published": True}, token=admin)
            self.assertIn("new-collection notification", live["message"])
            self.assertIsNotNone(live["data"]["published_at"])
            drops = self.call("get", "/site/notification/get_notifications?type=collection_drop", token=token)["data"]["items"]
            self.assertEqual([(n["title"], n["body"], n["link"]) for n in drops],
                             [(f"New collection: Drop {tag}", "Just in", f"/collections/{draft['id']}")])
            self.call("get", f"/site/collection/get_collection?collection_id={draft['id']}")
            for published in (False, True):
                self.call("post", "/collection/update", {"collection_id": draft['id'], "name": f"Drop {tag}", "hero": hero,
                                                                        "product_ids": [1], "is_published": published}, token=admin)
            self.assertEqual(self.call("get", "/site/notification/get_notifications?type=collection_drop", token=token)["data"]["total"], 1)
        finally:
            self.client.post("/collection/delete", json={"collection_id": draft['id']}, headers={"Authorization": f"Bearer {admin}"})

    def test_colour_pictures(self):
        _, admin, _ = self.admin()
        tag = uuid.uuid4().hex[:6]
        body = {
            "name": f"Colour Tee {tag}", "category_id": 2, "price": 40, "sizes": ["M"],
            "colours": [{"name": "Ink", "hex": "#112233", "is_main": True}, {"name": "Sand", "hex": "#ccbbaa"},
                        {"name": "Moss", "hex": "#4b5d3a"}],
            "images": [{"url": "images/shared.jpg", "alt": "Shared"}, {"url": "images/sand-1.jpg", "colour": "Sand"},
                       {"url": "images/sand-2.jpg", "colour": "sand"}],
            "variants": [{"colour": "Sand", "size": "M", "stock": 2}],
        }
        self.call("post", "/product/create", {**body, "images": [{"url": "images/x.jpg", "colour": "Plum"}]}, token=admin, code=400)
        p = self.call("post", "/product/create", body, token=admin, code=201)["data"]
        try:
            self.assertEqual([(i["url"], i["colour"]) for i in p["images"]],
                             [("images/shared.jpg", None), ("images/sand-1.jpg", "Sand"), ("images/sand-2.jpg", "Sand")])
            shop = self.call("get", f"/site/product/get_product?product_id={p['id']}")["data"]
            self.assertEqual([i["src"] for i in shop["images"]], ["images/shared.jpg"])
            by_name = {v["name"]: v for v in shop["variants"]}
            self.assertEqual([i["src"] for i in by_name["Sand"]["images"]], ["images/sand-1.jpg", "images/sand-2.jpg"])
            self.assertNotIn("images", by_name["Moss"])
            listed = self.call("get", f"/product/get_products?q=colour%20tee%20{tag}", token=admin)["data"]["items"]
            self.assertEqual(listed[0]["image"], "images/shared.jpg")
            order = self.guest_order([{"product_id": p["id"], "colour": "Sand", "size": "M", "quantity": 1}])
            self.assertEqual(order["lines"][0]["image"], "images/sand-1.jpg")
            edit = {**body, "colours": body["colours"][:1] + body["colours"][2:], "images": body["images"][:1], "variants": []}
            p = self.call("post", "/product/update", {**edit, "product_id": p['id']}, token=admin)["data"]
            self.assertEqual([(i["url"], i["colour"]) for i in p["images"]], [("images/shared.jpg", None)])
            edit["images"] = [{"url": "images/ink.jpg", "colour": "Ink"}]
            shop = self.call("post", "/product/update", {**edit, "product_id": p['id']}, token=admin)
            self.assertEqual([i["src"] for i in self.call("get", f"/site/product/get_product?product_id={p['id']}")["data"]["images"]], ["images/ink.jpg"])
            edit["images"] = [{"url": "images/moss.jpg", "colour": "Moss"}]
            self.call("post", "/product/update", {**edit, "product_id": p['id']}, token=admin)
            self.assertEqual([i["src"] for i in self.call("get", f"/site/product/get_product?product_id={p['id']}")["data"]["images"]], ["images/moss.jpg"])
            bad = self.call("post", "/product/update", {"product_id": p['id'], **edit, "images": []}, token=admin, code=400)
            self.assertIn("images", bad["errors"])
            self.call("post", "/product/update", {"product_id": p['id'], **edit, "images": [], "is_active": False}, token=admin)
            self.call("get", f"/site/product/get_product?product_id={p['id']}", code=404)
            refused = self.call("post", "/product/hide_or_show", {"product_id": p['id'], "is_active": True}, token=admin, code=409)
            self.assertIn("picture", refused["message"])
            self.call("post", "/product/hide_or_show", {"product_id": p['id'], "is_new": True}, token=admin)
        finally:
            gone = self.client.post("/product/delete", json={"product_id": p['id']}, headers={"Authorization": f"Bearer {admin}"})
        self.assertEqual(gone.status_code, 200, gone.get_json())

    def test_categories_have_no_picture(self):
        self.assertNotIn("image", self.call("get", "/site/category/get_categories")["data"][0])
        _, admin, _ = self.admin()
        self.assertNotIn("image", self.call("get", "/category/get_categories", token=admin)["data"][0])

    ITEM = [{"product_id": 4, "colour": "White", "size": "M", "quantity": 1}]

    def test_promo_codes(self):
        _, admin, _ = self.admin()
        welcome = self.call("post", "/site/promo_code/check", {"code": " welcome10 ", "subtotal": 120})["data"]
        self.assertEqual((welcome["code"], welcome["discount"]), ("WELCOME10", 12))
        low = self.call("post", "/site/promo_code/check", {"code": "WELCOME10", "subtotal": 99}, code=400)
        self.assertIn("promo_code", low["errors"])
        self.call("post", "/site/promo_code/check", {"code": "NOPE-CODE", "subtotal": 99}, code=400)

        code = f"T{uuid.uuid4().hex[:8].upper()}"
        self.call("post", "/promo_code/create", {"code": code, "kind": "percent", "value": 120}, token=admin, code=400)
        self.call("post", "/promo_code/create", {"code": code, "kind": "percent", "value": 20, "starts_on": "2026-05-02",
                                                 "ends_on": "2026-05-01"}, token=admin, code=400)
        promo = self.call("post", "/promo_code/create", {"code": code.lower(), "kind": "percent", "value": 20,
                                                         "min_subtotal": 30, "max_uses": 1, "description": "Test"}, token=admin, code=201)["data"]
        self.assertEqual((promo["code"], promo["state"], promo["used_count"]), (code, "live", 0))
        self.call("post", "/promo_code/create", {"code": code, "kind": "fixed", "value": 5}, token=admin, code=409)
        self.assertEqual(self.call("post", "/site/promo_code/check", {"code": code, "subtotal": 32})["data"]["discount"], 6.4)

        sku = "MS-004-WHITE-M"
        before = self.stock(sku)
        order = self.call("post", "/site/order/create", {"email": f"promo-{uuid.uuid4().hex[:8]}@example.com", "delivery": "standard",
                                              "ship_to": self.SHIP, "items": self.ITEM, "promo_code": code}, code=201)["data"]
        self.assertEqual((order["discount"], order["promo_code"], order["shipping"], order["total"]), (6.4, code, 8, 33.6))
        used = self.call("get", f"/promo_code/get_promo_code?promo_code_id={promo['id']}", token=admin)["data"]
        self.assertEqual((used["used_count"], used["state"], used["order_count"], used["discount_given"]), (1, "used-up", 1, 6.4))
        again = self.call("post", "/site/order/create", {"email": f"promo-{uuid.uuid4().hex[:8]}@example.com", "delivery": "standard",
                                              "ship_to": self.SHIP, "items": self.ITEM, "promo_code": code}, code=400)
        self.assertIn("promo_code", again["errors"])
        self.assertEqual(self.stock(sku), before - 1)
        listed = self.call("get", f"/order/get_orders?q={order['number']}", token=admin)["data"]["items"][0]
        self.assertEqual((listed["promo_code"], listed["discount"]), (code, 6.4))
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "cancelled"}, token=admin)
        self.assertEqual(self.call("get", f"/promo_code/get_promo_code?promo_code_id={promo['id']}", token=admin)["data"]["used_count"], 0)
        self.assertEqual(self.stock(sku), before)
        self.call("post", "/promo_code/toggle", {"promo_code_id": promo['id'], "is_active": False}, token=admin)
        self.call("post", "/site/promo_code/check", {"code": code, "subtotal": 50}, code=400)
        self.call("post", "/promo_code/delete", {"promo_code_id": promo['id']}, token=admin, code=409)
        spare = self.call("post", "/promo_code/create", {"code": code + "X", "kind": "fixed", "value": 500}, token=admin, code=201)["data"]
        self.assertEqual(self.call("post", "/site/promo_code/check", {"code": code + "X", "subtotal": 32})["data"]["discount"], 32)
        self.call("post", "/promo_code/delete", {"promo_code_id": spare['id']}, token=admin)
        self.call("get", f"/promo_code/get_promo_code?promo_code_id={spare['id']}", token=admin, code=404)
        self.assertTrue(any(p["code"] == code for p in self.call("get", "/promo_code/get_promo_codes", token=admin)["data"]))

    def test_customer_cancels_own_order(self):
        _, admin, _ = self.admin()
        uid, token, email = self.register()
        sku = "MS-004-WHITE-M"
        before = self.stock(sku)
        order = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": self.SHIP,
                                              "items": self.ITEM}, token=token, code=201)["data"]
        self.assertTrue(order["can_cancel"])
        _, other, _ = self.register()
        self.call("post", "/site/order/cancel", {"order_number": order['number']}, token=other, code=404)
        first = self.call("get", "/dashboard/get_dashboard?days=7", token=admin)["data"]["customer_cancellations"]
        done = self.call("post", "/site/order/cancel", {"order_number": order['number']}, token=token)["data"]
        self.assertEqual((done["status"], done["can_cancel"]), ("cancelled", False))
        self.assertEqual(self.stock(sku), before)
        self.call("post", "/site/order/cancel", {"order_number": order['number']}, token=token, code=409)
        detail = self.call("get", f"/order/get_order?order_number={order['number']}", token=admin)["data"]
        self.assertTrue(detail["cancelled_by_customer"])
        self.assertEqual((detail["history"][-1]["note"], detail["history"][-1]["changed_by"]), ("Cancelled by you", "Ada Test (customer)"))
        self.assertTrue(self.call("get", f"/order/get_orders?q={order['number']}", token=admin)["data"]["items"][0]["cancelled_by_customer"])
        self.assertEqual(self.call("get", "/dashboard/get_dashboard?days=7", token=admin)["data"]["customer_cancellations"], first + 1)
        moving = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": self.SHIP,
                                               "items": self.ITEM}, token=token, code=201)["data"]
        self.call("post", "/order/change_order_status", {"order_number": moving['number'], "status": "processing"}, token=admin)
        self.call("post", "/site/order/cancel", {"order_number": moving['number']}, token=token, code=409)
        self.assertFalse(self.call("get", f"/site/order/get_order?order_number={moving['number']}", token=token)["data"]["can_cancel"])
        self.assertFalse(self.call("get", f"/order/get_order?order_number={moving['number']}", token=admin)["data"]["cancelled_by_customer"])
        self.call("post", "/order/change_order_status", {"order_number": moving['number'], "status": "cancelled"}, token=admin)

    def test_account_blocking(self):
        aid, admin, _ = self.admin()
        uid, token, email = self.register()
        self.call("post", "/customer/block", {"customer_id": uid}, token=admin, code=400)
        self.call("post", "/customer/block", {"customer_id": aid, "blocked": True}, token=admin, code=409)
        other_admin, _, _ = self.admin()
        self.call("post", "/customer/block", {"customer_id": other_admin, "blocked": True}, token=admin, code=409)
        blocked = self.call("post", "/customer/block", {"customer_id": uid, "blocked": True, "reason": "Test"}, token=admin)["data"]
        self.assertEqual((blocked["block"]["blocked"], blocked["block"]["reason"]), (True, "Test"))
        self.call("get", "/site/auth/me", token=token, code=401)
        refused = self.call("post", "/site/auth/login", {"email": email, "password": PASSWORD}, code=403)
        self.assertIn("blocked", refused["message"])
        self.call("post", "/site/order/create", {"email": email.upper(), "delivery": "standard", "ship_to": self.SHIP,
                                      "items": self.ITEM}, code=403)
        found = self.call("get", f"/customer/get_customers?status=blocked&q={email}", token=admin)["data"]["items"]
        self.assertEqual([(c["id"], c["blocked"]) for c in found], [(uid, True)])
        self.assertEqual(self.call("get", f"/customer/get_customers?status=active&q={email}", token=admin)["data"]["items"], [])
        self.call("post", "/customer/change_role", {"customer_id": uid, "role": "admin"}, token=admin, code=409)
        self.call("get", "/customer/get_customers?status=gone", token=admin, code=400)
        self.call("post", "/customer/block", {"customer_id": uid, "blocked": False}, token=admin)
        back = self.call("post", "/site/auth/login", {"email": email, "password": PASSWORD})["data"]["token"]
        self.call("get", "/site/auth/me", token=back)
        self.assertEqual(self.call("get", f"/customer/get_customer?customer_id={uid}", token=admin)["data"]["block"],
                         {"blocked": False, "blocked_at": None, "reason": ""})

    def test_reviews(self):
        _, admin, _ = self.admin()
        uid, token, email = self.register(first_name="Selin", last_name="Kaya")
        self.assertEqual(self.call("get", "/site/review/get_my_review?product_id=4", token=token)["data"]["can_review"], False)
        self.call("get", "/site/review/get_my_review?product_id=4", code=401)
        review = {"rating": 5, "title": "Lovely", "body": "Soft and fits well."}
        self.call("post", "/site/review/create", {**review, "product_id": 4}, token=token, code=403)
        order = self.call("post", "/site/order/create", {"email": email, "delivery": "standard", "ship_to": self.SHIP,
                                              "items": self.ITEM}, token=token, code=201)["data"]
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "shipped"}, token=admin)
        self.call("post", "/site/review/create", {**review, "product_id": 4}, token=token, code=403)
        self.call("post", "/order/change_order_status", {"order_number": order['number'], "status": "delivered"}, token=admin)
        self.assertEqual(self.call("get", "/site/review/get_my_review?product_id=4", token=token)["data"],
                         {"can_review": True, "reason": "", "review": None})
        self.call("post", "/site/review/create", {"product_id": 4, **review, "rating": 6}, token=token, code=400)
        self.call("post", "/site/review/create", {"product_id": 4, **review, "body": "short"}, token=token, code=400)
        self.call("post", "/site/review/create", {**review, "product_id": 999999}, token=token, code=404)
        pending_before = self.call("get", "/dashboard/get_dashboard?days=7", token=admin)["data"]["pending_reviews"]
        made = self.call("post", "/site/review/create", {**review, "product_id": 4}, token=token, code=201)["data"]
        self.assertEqual(made["status"], "pending")
        self.call("post", "/site/review/create", {**review, "product_id": 4}, token=token, code=409)
        mine = self.call("get", "/site/review/get_my_review?product_id=4", token=token)["data"]
        self.assertEqual((mine["can_review"], mine["review"]["id"]), (False, made["id"]))
        self.assertEqual(self.call("get", "/dashboard/get_dashboard?days=7", token=admin)["data"]["pending_reviews"], pending_before + 1)

        def shown():
            return [r for r in self.call("get", "/site/product/get_product?product_id=4")["data"]["reviews"] if r["title"] == "Lovely" and r["author"] == "Selin K."]
        self.assertEqual(shown(), [])
        queue = self.call("get", f"/review/get_reviews?status=pending&q={email}", token=admin)["data"]
        self.call("get", "/review/get_reviews?status=nope", token=admin, code=400)
        self.assertEqual([(r["id"], r["email"], r["product_id"]) for r in queue["items"]], [(made["id"], email, 4)])
        self.assertGreaterEqual(queue["status_counts"]["pending"], 1)
        self.call("post", "/review/change_status", {"review_id": made['id'], "status": "approved"}, token=admin)
        self.assertEqual(len(shown()), 1)
        with app.app_context():
            expected = round(float(db.scalar("SELECT AVG(CAST(rating AS DECIMAL(4,2))) FROM dbo.ProductReviews "
                                             "WHERE product_id = 4 AND status = N'approved'")), 1)
        self.assertAlmostEqual(float(self.call("get", "/site/product/get_product?product_id=4")["data"]["rating"]), expected, places=1)
        self.call("post", "/review/change_status", {"review_id": made['id'], "status": "hidden"}, token=admin)
        self.assertEqual(shown(), [])
        self.call("post", "/review/change_status", {"review_id": made['id'], "status": "maybe"}, token=admin, code=400)
        self.call("post", "/review/delete", {"review_id": made['id']}, token=admin)
        self.call("post", "/review/delete", {"review_id": made['id']}, token=admin, code=404)
        self.assertTrue(self.call("get", "/site/review/get_my_review?product_id=4", token=token)["data"]["can_review"])

    def test_content(self):
        _, admin, _ = self.admin()
        uid, token, _ = self.register()
        content = self.call("get", "/site/content/get")["data"]
        self.assertEqual(sorted(content["pages"]), ["about", "delivery-returns", "faq", "privacy", "size-guide", "terms"])
        self.assertTrue(content["pages"]["faq"]["accordion"])
        self.assertEqual([t["key"] for t in content["size_guide"]], ["women", "men", "denim"])
        self.assertEqual(content["home"]["hero"]["collection_id"], 1)
        self.assertIn("{support_email}", str(content["pages"]))
        self.call("get", "/content/get_pages", token=token, code=403)

        pages = {p["page_key"]: p for p in self.call("get", "/content/get_pages", token=admin)["data"]}
        about = pages["about"]
        keep = {k: about[k] for k in ("eyebrow", "title", "intro", "accordion", "updated", "sections")}
        try:
            saved = self.call("post", "/content/update_page", {"page_key": 'about', **keep, "title": "About us",
                                                             "sections": [{"heading": "Who", "body": ["We make clothes."], "list": ["One"]}]}, token=admin)["data"]
            self.assertEqual(saved["sections"], [{"heading": "Who", "body": ["We make clothes."], "list": ["One"]}])
            self.assertEqual(self.call("get", "/site/content/get")["data"]["pages"]["about"]["title"], "About us")
            self.call("post", "/content/update_page", {"page_key": 'about', **keep, "title": ""}, token=admin, code=400)
            self.call("post", "/content/update_page", {"page_key": 'about', **keep, "sections": [{"heading": ""}]}, token=admin, code=400)
            self.call("post", "/content/update_page", {**keep, "page_key": 'nope'}, token=admin, code=404)
        finally:
            self.call("post", "/content/update_page", {**keep, "page_key": 'about'}, token=admin)
        self.assertEqual(self.call("get", "/site/content/get")["data"]["pages"]["about"]["title"], about["title"])

        women = next(t for t in self.call("get", "/content/get_size_tables", token=admin)["data"] if t["key"] == "women")
        keep_t = {k: women[k] for k in ("title", "caption", "headers", "rows")}
        try:
            self.call("post", "/content/update_size_table", {"table_key": 'women', **keep_t, "rows": [["XS"]]}, token=admin, code=400)
            changed = self.call("post", "/content/update_size_table", {"table_key": 'women', **keep_t, "headers": ["size", "Bust"], "rows": [["S", "86"]]}, token=admin)["data"]
            self.assertEqual(changed["rows"], [["S", "86"]])
            self.call("post", "/content/update_size_table", {**keep_t, "table_key": 'kids'}, token=admin, code=404)
        finally:
            self.call("post", "/content/update_size_table", {**keep_t, "table_key": 'women'}, token=admin)

        banners = self.call("get", "/content/get_banners", token=admin)["data"]
        hero, feature = banners["hero"], banners["feature"]
        self.assertEqual((hero["collection_id"], feature["collection_id"]), (1, 2))
        try:
            self.call("post", "/content/update_banner", {"placement": 'hero', "collection_id": 99999}, token=admin, code=400)
            self.call("post", "/content/update_banner", {"placement": 'hero'}, token=admin, code=400)
            off = self.call("post", "/content/update_banner", {"placement": 'feature', "collection_id": 3, "is_active": False}, token=admin)["data"]
            self.assertEqual((off["is_active"], off["collection_id"]), (False, 3))
            self.assertFalse(self.call("get", "/site/content/get")["data"]["home"]["feature"]["is_active"])
            hero2 = self.call("post", "/content/update_banner", {"placement": 'hero', "collection_id": 4, "is_active": False}, token=admin)["data"]
            self.assertEqual((hero2["is_active"], hero2["collection_id"]), (True, 4))
            self.call("post", "/content/update_banner", {"placement": 'side', "collection_id": 1}, token=admin, code=404)
        finally:
            self.call("post", "/content/update_banner", {"placement": 'hero', "collection_id": hero["collection_id"]}, token=admin)
            self.call("post", "/content/update_banner", {"placement": 'feature', "collection_id": feature["collection_id"],
                                                             "is_active": feature["is_active"]}, token=admin)

    def test_bulk_discount(self):
        _, admin, _ = self.admin()
        before = self.call("get", "/site/product/get_product?product_id=7")["data"]
        try:
            done = self.call("post", "/product/bulk_discount", {"target": "category", "id": 5, "discount_type": "percentage",
                                                          "discount_amount": 10}, token=admin)["data"]
            self.assertEqual(done["updated"], 1)
            after = self.call("get", "/site/product/get_product?product_id=7")["data"]
            self.assertEqual((after["discount_type"], after["final_price"]), ("percentage", round(before["price"] * 0.9, 2)))
            self.call("post", "/product/bulk_discount", {"target": "category", "id": 5, "discount_type": "price",
                                                   "discount_amount": 100000}, token=admin, code=400)
            self.call("post", "/product/bulk_discount", {"target": "brand", "id": 5}, token=admin, code=400)
            self.call("post", "/product/bulk_discount", {"target": "collection", "id": 99999}, token=admin, code=404)
            col = self.call("post", "/collection/create", {"name": "Bulk test", "notify": False, "is_published": False,
                                                           "hero": {"src": "images/hero.jpg"}, "product_ids": [7]}, token=admin, code=201)["data"]
            try:
                done = self.call("post", "/product/bulk_discount", {"target": "collection", "id": col["id"], "discount_type": "price",
                                                              "discount_amount": 5}, token=admin)["data"]
                self.assertEqual(done["updated"], 1)
                self.assertEqual(self.call("get", "/site/product/get_product?product_id=7")["data"]["final_price"], before["price"] - 5)
            finally:
                self.call("post", "/collection/delete", {"collection_id": col['id']}, token=admin)
        finally:
            self.call("post", "/product/bulk_discount", {"target": "category", "id": 5, "discount_type": None}, token=admin)
        self.assertIsNone(self.call("get", "/site/product/get_product?product_id=7")["data"]["discount_type"])

    def test_uploads(self):
        from unittest import mock
        import io
        _, admin, _ = self.admin()
        headers = {"Authorization": f"Bearer {admin}"}
        res = self.client.post("/product/upload_image", headers=headers, content_type="multipart/form-data",
                               data={"file": (io.BytesIO(b"\x89PNG fake"), "a.png", "image/png")})
        self.assertEqual(res.status_code, 503)
        fake = {"secure_url": "https://res.cloudinary.com/demo/image/upload/v1/maison/a.png", "width": 10, "height": 20}
        with mock.patch.multiple("extensions.config", CLOUDINARY_CLOUD_NAME="demo", CLOUDINARY_API_KEY="k",
                                 CLOUDINARY_API_SECRET="s"), \
                mock.patch("urllib.request.urlopen") as opened:
            opened.return_value.__enter__.return_value.read.return_value = __import__("json").dumps(fake).encode()
            res = self.client.post("/product/upload_image", headers=headers, content_type="multipart/form-data",
                                   data={"file": (io.BytesIO(b"\x89PNG fake"), "a.png", "image/png")})
            self.assertEqual(res.status_code, 201)
            self.assertEqual(res.get_json()["data"], {"url": fake["secure_url"], "width": 10, "height": 20})
            sent = opened.call_args[0][0]
            self.assertIn("/v1_1/demo/image/upload", sent.full_url)
            res = self.client.post("/product/upload_image", headers=headers, content_type="multipart/form-data",
                                   data={"file": (io.BytesIO(b"x"), "a.txt", "text/plain")})
            self.assertEqual(res.status_code, 400)
        res = self.client.post("/product/upload_image", headers=headers, content_type="multipart/form-data", data={})
        self.assertEqual(res.status_code, 400)

    def test_newsletter_admin(self):
        _, admin, _ = self.admin()
        email = f"news-{uuid.uuid4().hex[:8]}@example.com"
        self.call("post", "/site/newsletter/subscribe", {"email": email}, code=201)
        found = self.call("get", f"/newsletter/get_subscribers?q={email}", token=admin)["data"]
        self.assertEqual([(s["email"], s["customer"]) for s in found["items"]], [(email, None)])
        self.assertGreaterEqual(found["all_total"], found["total"])
        res = self.client.get(f"/newsletter/export?q={email}", headers={"Authorization": f"Bearer {admin}"})
        self.assertEqual(res.status_code, 200)
        self.assertIn("text/csv", res.headers["Content-Type"])
        self.assertIn("attachment", res.headers["Content-Disposition"])
        lines = res.get_data(as_text=True).lstrip("﻿").splitlines()
        self.assertEqual(lines[0], "email,subscribed_at_utc,customer_name")
        self.assertEqual([line.split(",")[0] for line in lines[1:]], [email])
        self.assertEqual(self.client.get("/newsletter/export").status_code, 401)
        uid, token, member = self.register(newsletter=True)
        mine = self.call("get", f"/newsletter/get_subscribers?q={member}", token=admin)["data"]["items"]
        self.assertEqual(mine[0]["customer"], {"id": uid, "name": "Ada Test"})
        self.call("post", "/newsletter/delete", {"subscription_id": mine[0]['id']}, token=admin)
        self.assertFalse(self.call("get", "/site/auth/me", token=token)["data"]["preferences"]["newsletter"])
        self.call("post", "/newsletter/delete", {"subscription_id": found['items'][0]['id']}, token=admin)
        self.call("post", "/newsletter/delete", {"subscription_id": found['items'][0]['id']}, token=admin, code=404)
        self.assertEqual(self.call("get", f"/newsletter/get_subscribers?q={email}", token=admin)["data"]["items"], [])

    def test_low_stock_setting(self):
        _, admin, _ = self.admin()
        base = {"store_name": "MAISON", "currency": "USD", "free_shipping_from": 150,
                "shipping": {"standard": 8, "express": 18}, "returns_days": 30}
        try:
            self.call("post", "/settings/update", {**base, "low_stock_at": 101}, token=admin, code=400)
            self.call("post", "/settings/update", {**base, "low_stock_at": 0}, token=admin)
            self.assertEqual(self.call("get", "/site/product/get_product?product_id=1")["data"]["few_left"], {})
            self.call("post", "/settings/update", {**base, "low_stock_at": 5}, token=admin)
            self.assertEqual(self.call("get", "/site/settings/get")["data"]["low_stock_at"], 5)
            self.assertIn("S", self.call("get", "/site/product/get_product?product_id=1")["data"]["few_left"])
        finally:
            self.call("post", "/settings/update", {**base, "low_stock_at": 3}, token=admin)
        self.assertEqual(self.call("get", "/site/product/get_product?product_id=1")["data"]["few_left"], {"S": 2})

    def test_normalised_schema(self):
        _, admin, _ = self.admin()
        tag = uuid.uuid4().hex[:6]
        url = f"images/shared-{tag}.jpg"
        body = {"name": f"Norm Tee {tag}", "category_id": 2, "price": 40, "sizes": ["M"],
                "colours": [{"name": "Ink", "hex": "#112233"}], "images": [{"url": url, "width": 800, "height": 1000}],
                "variants": [{"colour": "Ink", "size": "M", "stock": 5}]}
        a = self.call("post", "/product/create", body, token=admin, code=201)["data"]
        b = self.call("post", "/product/create", {**body, "name": f"Norm Tee B {tag}",
                                                  "images": [{"url": url, "colour": "Ink", "width": 900, "height": 1000}]}, token=admin, code=201)["data"]
        try:
            with app.app_context():
                self.assertEqual(db.scalar("SELECT COUNT(*) FROM dbo.Pictures WHERE url = ?", url), 1)
                self.assertEqual(db.scalar("SELECT width FROM dbo.Pictures WHERE url = ?", url), 900)
            self.assertEqual(self.call("get", f"/site/product/get_product?product_id={a['id']}")["data"]["images"][0]["width"], 900)
            with app.app_context():
                colour = db.scalar("SELECT id AS colour_id FROM dbo.ProductColours WHERE product_id = ?", a["id"])
                with self.assertRaises(Exception):
                    with db.transaction():
                        db.execute("INSERT INTO dbo.ProductVariants (colour_id, size, sku, stock) VALUES (?, N'XXL', ?, 0)",
                                   colour, f"NORM-{tag}")
            order = self.guest_order([{"product_id": a["id"], "colour": "Ink", "size": "M", "quantity": 2}])
            with app.app_context():
                row = db.one("SELECT subtotal, total, shipping, discount FROM dbo.OrdersWithTotals WHERE order_number = ?",
                             order["number"])
            self.assertEqual(float(row["subtotal"]), 80.0)
            self.assertEqual(float(order["total"]), float(row["subtotal"] - row["discount"] + row["shipping"]))
            self.assertEqual(float(order["lines"][0]["line_total"]), 80.0)
            self.assertEqual(order["ship_to"]["email"], order["email"])
        finally:
            for pid in (a["id"], b["id"]):
                self.call("post", "/product/delete", {"product_id": pid}, token=admin)
        with app.app_context():
            self.assertEqual(db.scalar("SELECT COUNT(*) FROM dbo.Pictures WHERE url = ?", url), 0)

    def test_health(self):
        self.assertEqual(self.call("get", "/health")["data"], {"ok": True, "database": True})


if __name__ == "__main__":
    unittest.main()
