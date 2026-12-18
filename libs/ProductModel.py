from flask import current_app
import json
import re
import unicodedata

from database import db
from libs.ResponseLib import ApiError
from utils.price_util import check_discount, final_price
from utils.validation_util import text, to_int
from utils.admin_util import HEX_RE, Fields, flag, like
from utils.picture_util import forget_unused, picture_id

GENDERS = ("women", "men", "unisex")
SORTS = {
    "name": "p.name ASC, p.id ASC",
    "price-asc": "p.price ASC, p.id ASC",
    "price-desc": "p.price DESC, p.id ASC",
    "stock-asc": "s.stock ASC, p.id ASC",
    "newest": "p.id DESC",
}
DEFAULT_SORT = "p.id ASC"
DEFAULT_IMAGE = (1200, 1500)
NOT_FOUND = "That product doesn't exist."


NO_PICTURE = "Add at least one picture before showing this product in the shop, or hide it."


def _sku_part(value: str) -> str:
    plain = unicodedata.normalize("NFKD", str(value or "").replace("ı", "i")).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^A-Za-z0-9]+", "", plain).upper()[:6] or "X"


VARIANTS_OF = "SELECT v.id AS variant_id FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id "


def _forget_variants(where: str, *params) -> None:
    db.execute(f"DELETE FROM dbo.CartItems WHERE variant_id IN ({VARIANTS_OF}WHERE {where})", *params)
    db.execute(f"UPDATE dbo.OrderItems SET variant_id = NULL WHERE variant_id IN ({VARIANTS_OF}WHERE {where})", *params)


class ProductModel:
    def __init__(self):
        self.db = current_app.db

    def get_products(self, *, q=None, category=None, active=None, stock=None, low=5, sort=None, skip=0, limit=20) -> dict:
        where, params = [], []
        if category:
            where.append("c.id = ?")
            params.append(category)
        if active is not None:
            where.append("p.is_active = ?")
            params.append(1 if active else 0)
        if stock == "out":
            where.append("s.out_count > 0")
        elif stock == "low":
            where.append("s.low_count > 0")
        for word in (q or "").split()[:8]:
            pattern = like(word)
            where.append("(p.name LIKE ? OR EXISTS (SELECT 1 FROM dbo.ProductVariants sv "
                         "JOIN dbo.ProductColours spc ON spc.id = sv.colour_id WHERE spc.product_id = p.id AND sv.sku LIKE ?))")
            params += [pattern] * 2
        sql_where = ("WHERE " + " AND ".join(where)) if where else ""
        rows = self.db.all(
            "SELECT p.id AS product_id, p.name, p.price, p.discount_type, p.discount_amount, p.gender, p.is_active, p.is_new, p.created_at, "
            "  c.id AS category_id, c.name AS category_name, "
            "  COALESCE((SELECT TOP 1 x.url FROM dbo.ProductImages i JOIN dbo.Pictures x ON x.id = i.picture_id "
            "     WHERE i.product_id = p.id ORDER BY i.sort_order, i.id), "
            "   (SELECT TOP 1 x.url FROM dbo.ColourImages i JOIN dbo.Pictures x ON x.id = i.picture_id "
            "     JOIN dbo.ProductColours ipc ON ipc.id = i.colour_id WHERE ipc.product_id = p.id "
            "     ORDER BY ipc.is_main DESC, i.sort_order, i.id)) AS image, "
            "  COALESCE((SELECT TOP 1 i.fit_to_box FROM dbo.ProductImages i "
            "     WHERE i.product_id = p.id ORDER BY i.sort_order, i.id), "
            "   (SELECT TOP 1 i.fit_to_box FROM dbo.ColourImages i "
            "     JOIN dbo.ProductColours ipc ON ipc.id = i.colour_id WHERE ipc.product_id = p.id "
            "     ORDER BY ipc.is_main DESC, i.sort_order, i.id), 0) AS image_fit, "
            "  COALESCE(s.stock, 0) AS stock, COALESCE(s.variants, 0) AS variants, COALESCE(s.out_count, 0) AS out_count, "
            "  COALESCE(s.low_count, 0) AS low_count, COUNT(*) OVER () AS total "
            "FROM dbo.Products p JOIN dbo.Categories c ON c.id = p.category_id "
            "OUTER APPLY (SELECT SUM(v.stock) AS stock, COUNT(*) AS variants, "
            "  SUM(CASE WHEN v.stock = 0 THEN 1 ELSE 0 END) AS out_count, "
            "  SUM(CASE WHEN v.stock <= ? THEN 1 ELSE 0 END) AS low_count "
            "  FROM dbo.ProductVariants v JOIN dbo.ProductColours vc ON vc.id = v.colour_id WHERE vc.product_id = p.id) s "
            f"{sql_where} ORDER BY {SORTS.get(sort or '', DEFAULT_SORT)} "
            "OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
            low, *params, skip, limit,
        )
        return {
            "items": [{
                "id": r["product_id"], "name": r["name"], "price": r["price"], "discount_type": r["discount_type"],
                "discount_amount": r["discount_amount"],
                "final_price": final_price(r["price"], r["discount_type"], r["discount_amount"]),
                "gender": r["gender"], "is_active": bool(r["is_active"]), "is_new": bool(r["is_new"]), "created_at": r["created_at"],
                "category": {"id": r["category_id"], "name": r["category_name"]},
                "image": r["image"], "image_fit_to_box": bool(r["image_fit"]), "stock": r["stock"], "variant_count": r["variants"],
                "out_of_stock": r["out_count"], "low_stock": r["low_count"],
            } for r in rows],
            "total": rows[0]["total"] if rows else 0, "skip": skip, "limit": limit,
        }

    def get_product(self, product_id: int):
        p = self.db.one(
            "SELECT p.*, r.rating, c.name AS category_name FROM dbo.Products p "
            "JOIN dbo.Categories c ON c.id = p.category_id "
            "JOIN dbo.ProductRatings r ON r.product_id = p.id WHERE p.id = ?", product_id,
        )
        if not p:
            return None
        colours = self.db.all("SELECT id AS colour_id, name, hex, is_main, price_override FROM dbo.ProductColours "
                         "WHERE product_id = ? ORDER BY sort_order, id", product_id)
        variants = self.db.all(
            "SELECT v.id AS variant_id, v.colour_id, pc.name AS colour, v.size, v.sku, v.stock "
            "FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id "
            "LEFT JOIN dbo.ProductSizes ps ON ps.product_id = pc.product_id AND ps.size = v.size "
            "WHERE pc.product_id = ? ORDER BY pc.sort_order, pc.id, ps.sort_order, v.id", product_id,
        )
        return {
            "id": p["id"], "name": p["name"],
            "category_id": p["category_id"], "category": {"id": p["category_id"], "name": p["category_name"]},
            "gender": p["gender"], "price": p["price"], "discount_type": p["discount_type"],
            "discount_amount": p["discount_amount"],
            "final_price": final_price(p["price"], p["discount_type"], p["discount_amount"]),
            "description": p["description"], "care": p["care"], "rating": p["rating"],
            "is_new": bool(p["is_new"]), "is_active": bool(p["is_active"]), "created_at": p["created_at"],
            "sizes": [r["size"] for r in self.db.all("SELECT size FROM dbo.ProductSizes WHERE product_id = ? ORDER BY sort_order", product_id)],
            "colours": [{"id": c["colour_id"], "name": c["name"], "hex": c["hex"], "is_main": bool(c["is_main"]),
                         "price_override": c["price_override"]} for c in colours],
            "images": [{"url": r["url"], "alt": r["alt"], "width": r["width"], "height": r["height"], "colour": r["colour"],
                        "fit_to_box": bool(r["fit_to_box"])}
                       for r in self.db.all(
                "SELECT x.url, i.alt, x.width, x.height, i.fit_to_box, NULL AS colour, i.sort_order, i.id AS image_id, 0 AS own "
                "FROM dbo.ProductImages i JOIN dbo.Pictures x ON x.id = i.picture_id WHERE i.product_id = ? "
                "UNION ALL "
                "SELECT x.url, i.alt, x.width, x.height, i.fit_to_box, pc.name, i.sort_order, i.id AS image_id, 1 "
                "FROM dbo.ColourImages i JOIN dbo.Pictures x ON x.id = i.picture_id "
                "JOIN dbo.ProductColours pc ON pc.id = i.colour_id WHERE pc.product_id = ? "
                "ORDER BY sort_order, own, image_id", product_id, product_id)],
            "details": [r["text"] for r in self.db.all("SELECT text FROM dbo.ProductDetails WHERE product_id = ? ORDER BY sort_order", product_id)],
            "collection_ids": [r["collection_id"] for r in self.db.all(
                "SELECT cp.collection_id FROM dbo.CollectionProducts cp JOIN dbo.Collections c ON c.id = cp.collection_id "
                "WHERE cp.product_id = ? ORDER BY c.sort_order, c.id", product_id)],
            "variants": [{"id": v["variant_id"], "colour_id": v["colour_id"], "colour": v["colour"], "size": v["size"],
                          "sku": v["sku"], "stock": v["stock"]} for v in variants],
            "total_stock": sum(v["stock"] for v in variants),
            "review_count": self.db.scalar("SELECT COUNT(*) FROM dbo.ProductReviews WHERE product_id = ?", product_id) or 0,
        }

    def parse_product(self, b: dict) -> dict:
        f = Fields(b)
        d = {
            "name": f.text("name", 160, required=True),
            "description": f.text("description", 2000),
            "care": f.text("care", 400),
            "price": f.money("price", required=True),
            "discount_amount": f.money("discount_amount"),
            "is_new": f.boolean("is_new", False),
            "is_active": f.boolean("is_active", True),
        }
        d["discount_type"] = text(b.get("discount_type")).lower() or None
        d["gender"] = text(b.get("gender")).lower() or "unisex"
        if d["gender"] not in GENDERS:
            f.fail("gender", "Use women, men or unisex.")
        d["category_id"] = to_int(b.get("category_id"))
        if d["category_id"] is None:
            f.fail("category_id", "Pick a category.")

        raw_sizes = b.get("sizes") if isinstance(b.get("sizes"), list) else []
        sizes = []
        for s in raw_sizes:
            s = text(s)
            if s and s not in sizes:
                sizes.append(s)
        if not sizes:
            f.fail("sizes", "Add at least one size.")
        elif len(sizes) > 20 or any(len(s) > 20 for s in sizes):
            f.fail("sizes", "Use up to 20 sizes of up to 20 characters.")
        d["sizes"] = sizes

        raw_colours = b.get("colours") if isinstance(b.get("colours"), list) else []
        colours, seen = [], set()
        for n, c in enumerate(raw_colours[:20]):
            c = c if isinstance(c, dict) else {}
            name, hex_ = text(c.get("name")), text(c.get("hex"))
            if not name or len(name) > 60:
                f.fail(f"colours[{n}].name", "Give the colour a name of up to 60 characters.")
            elif name.lower() in seen:
                f.fail(f"colours[{n}].name", "Each colour needs its own name.")
            seen.add(name.lower())
            if not HEX_RE.match(hex_):
                f.fail(f"colours[{n}].hex", "Use a colour code like #1A2B3C.")
            sub = Fields(c)
            override = sub.money("price_override")
            if sub.errors:
                f.fail(f"colours[{n}].price_override", "Enter an amount of 0 or more, or leave it empty.")
            colours.append({"id": to_int(c.get("id")), "name": name, "hex": hex_.upper(),
                            "is_main": flag(c.get("is_main")) is True, "price_override": override})
        if not colours:
            f.fail("colours", "Add at least one colour.")
        elif len(raw_colours) > 20:
            f.fail("colours", "Use up to 20 colours.")
        mains = [c for c in colours if c["is_main"]]
        if len(mains) > 1:
            f.fail("colours", "Mark only one colour as the main one.")
        elif colours and not mains:
            colours[0]["is_main"] = True
        d["colours"] = colours
        prices = [x for x in [d["price"], *(c["price_override"] for c in colours)] if x is not None]
        check_discount(f, d["discount_type"], d["discount_amount"], min(prices) if prices else None)

        images = []
        raw_images = b.get("images") if isinstance(b.get("images"), list) else []
        for n, i in enumerate(raw_images[:20]):
            i = i if isinstance(i, dict) else {}
            url = text(i.get("url") or i.get("src"))
            if not url or len(url) > 400:
                f.fail(f"images[{n}].url", "Add the picture's address (up to 400 characters).")
            sub = Fields(i)
            w = sub.integer("width", 1, 20000, DEFAULT_IMAGE[0])
            h = sub.integer("height", 1, 20000, DEFAULT_IMAGE[1])
            if sub.errors:
                f.fail(f"images[{n}].size", "Width and height are whole numbers of pixels.")
            fit_field = Fields(i)
            fit = fit_field.boolean("fit_to_box", False)
            if fit_field.errors:
                f.fail(f"images[{n}].fit_to_box", "Use true or false.")
            colour = text(i.get("colour"))
            if colour and colour.lower() not in seen:
                f.fail(f"images[{n}].colour", "Pick one of this product's colours, or leave it for every colour.")
            images.append({"url": url, "alt": text(i.get("alt"), 300), "width": w, "height": h,
                           "colour": colour.lower() or None, "fit_to_box": fit})
        d["images"] = images

        raw_details = b.get("details") if isinstance(b.get("details"), list) else []
        d["details"] = [text(x, 300) for x in raw_details[:20] if text(x)]

        raw_collections = b.get("collection_ids") if isinstance(b.get("collection_ids"), list) else []
        d["collection_ids"] = list(dict.fromkeys(i for i in (to_int(x) for x in raw_collections) if i is not None))

        d["variants"] = []
        raw_variants = b.get("variants") if isinstance(b.get("variants"), list) else []
        for n, v in enumerate(raw_variants[:400]):
            v = v if isinstance(v, dict) else {}
            sub = Fields(v)
            stock = sub.integer("stock", 0, 1_000_000)
            sku = text(v.get("sku")).upper()
            if sub.errors:
                f.fail(f"variants[{n}].stock", "Stock is a whole number from 0 to 1000000.")
            if len(sku) > 40:
                f.fail(f"variants[{n}].sku", "Use 40 characters or fewer.")
            d["variants"].append({"colour": text(v.get("colour")).lower(), "size": text(v.get("size")), "stock": stock,
                                  "sku": sku or None})
        f.check()
        return d

    def create_product(self, d: dict) -> int:
        return self._save_product(d)

    def update_product(self, product_id: int, d: dict) -> int:
        return self._save_product(d, product_id)

    def _save_product(self, d: dict, product_id: int | None = None) -> int:
        with self.db.transaction():
            errors = {}
            if not self.db.scalar("SELECT 1 FROM dbo.Categories WHERE id = ?", d["category_id"]):
                errors["category_id"] = "That category doesn't exist."
            if d["collection_ids"]:
                found = {r["collection_id"] for r in self.db.all(
                    "SELECT id AS collection_id FROM dbo.Collections WHERE id IN "
                    "(SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ','))", ",".join(map(str, d["collection_ids"])))}
                if set(d["collection_ids"]) - found:
                    errors["collection_ids"] = "One of those collections doesn't exist."
            if d["is_active"] and not d["images"]:
                errors["images"] = NO_PICTURE
            if errors:
                raise ApiError(400, "Check the highlighted fields.", errors)
            fields = (d["name"], d["category_id"], d["gender"], d["price"], d["discount_type"], d["discount_amount"],
                      d["description"], d["care"], 1 if d["is_new"] else 0, 1 if d["is_active"] else 0)
            if product_id is None:
                product_id = self.db.scalar(
                    "INSERT INTO dbo.Products (name, category_id, gender, price, discount_type, discount_amount, description, care, is_new, is_active) "
                    "OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", *fields)
            else:
                if not self.db.scalar("SELECT 1 FROM dbo.Products WITH (UPDLOCK) WHERE id = ?", product_id):
                    raise ApiError(404, NOT_FOUND)
                self.db.execute(
                    "UPDATE dbo.Products SET name = ?, category_id = ?, gender = ?, price = ?, discount_type = ?, discount_amount = ?, "
                    "description = ?, care = ?, is_new = ?, is_active = ? WHERE id = ?", *fields, product_id)

            self.db.execute("DELETE FROM dbo.ProductImages WHERE product_id = ?", product_id)
            self.db.execute("DELETE i FROM dbo.ColourImages i JOIN dbo.ProductColours pc ON pc.id = i.colour_id "
                       "WHERE pc.product_id = ?", product_id)
            self._save_sizes(product_id, d["sizes"])
            colour_ids = self._save_colours(product_id, d["colours"])
            self._save_variants(product_id, d, colour_ids)
            for n, i in enumerate(d["images"]):
                pic = picture_id(i["url"], i["width"], i["height"])
                if i["colour"]:
                    self.db.execute("INSERT INTO dbo.ColourImages (colour_id, picture_id, alt, fit_to_box, sort_order) "
                               "VALUES (?, ?, ?, ?, ?)", colour_ids[i["colour"]], pic, i["alt"], 1 if i["fit_to_box"] else 0, n)
                else:
                    self.db.execute("INSERT INTO dbo.ProductImages (product_id, picture_id, alt, fit_to_box, sort_order) "
                               "VALUES (?, ?, ?, ?, ?)", product_id, pic, i["alt"], 1 if i["fit_to_box"] else 0, n)
            forget_unused()
            self.db.execute("DELETE FROM dbo.ProductDetails WHERE product_id = ?", product_id)
            for n, t in enumerate(d["details"]):
                self.db.execute("INSERT INTO dbo.ProductDetails (product_id, sort_order, text) VALUES (?, ?, ?)", product_id, n, t)
            self._save_collections(product_id, d["collection_ids"])
        return product_id

    def _save_sizes(self, product_id: int, sizes: list[str]) -> None:
        size_list = json.dumps(sizes)
        _forget_variants("pc.product_id = ? AND v.size NOT IN (SELECT value FROM OPENJSON(?))", product_id, size_list)
        self.db.execute("DELETE v FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id "
                   "WHERE pc.product_id = ? AND v.size NOT IN (SELECT value FROM OPENJSON(?))", product_id, size_list)
        self.db.execute("DELETE FROM dbo.ProductSizes WHERE product_id = ?", product_id)
        for n, s in enumerate(sizes):
            self.db.execute("INSERT INTO dbo.ProductSizes (product_id, size, sort_order) VALUES (?, ?, ?)", product_id, s, n)

    def _save_colours(self, product_id: int, colours: list[dict]) -> dict[str, int]:
        existing = self.db.all("SELECT id AS colour_id, name FROM dbo.ProductColours WHERE product_id = ?", product_id)
        by_id = {r["colour_id"]: r for r in existing}
        by_name = {r["name"].lower(): r["colour_id"] for r in existing}
        keep: dict[int, dict] = {}
        for c in colours:
            cid = c["id"] if c["id"] in by_id and c["id"] not in keep else by_name.get(c["name"].lower())
            if cid is not None and cid not in keep:
                keep[cid] = c
                c["_id"] = cid
        gone = [cid for cid in by_id if cid not in keep]
        if gone:
            gone_list = ",".join(map(str, gone))
            _forget_variants("v.colour_id IN (SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ','))", gone_list)
            self.db.execute("DELETE FROM dbo.ProductColours WHERE id IN (SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ','))",
                       gone_list)
        for cid in keep:
            self.db.execute("UPDATE dbo.ProductColours SET name = CONCAT(N'~', id) WHERE id = ?", cid)
        ids = {}
        for n, c in enumerate(colours):
            if "_id" in c:
                self.db.execute("UPDATE dbo.ProductColours SET name = ?, hex = ?, is_main = ?, price_override = ?, sort_order = ? "
                           "WHERE id = ?", c["name"], c["hex"], 1 if c["is_main"] else 0, c["price_override"], n, c["_id"])
                ids[c["name"].lower()] = c["_id"]
            else:
                ids[c["name"].lower()] = self.db.scalar(
                    "INSERT INTO dbo.ProductColours (product_id, name, hex, is_main, price_override, sort_order) "
                    "OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?)",
                    product_id, c["name"], c["hex"], 1 if c["is_main"] else 0, c["price_override"], n)
        return ids

    def _save_variants(self, product_id: int, d: dict, colour_ids: dict[str, int]) -> None:
        have = {(r["colour_id"], r["size"]): r["variant_id"]
                for r in self.db.all("SELECT v.id AS variant_id, v.colour_id, v.size FROM dbo.ProductVariants v "
                                "JOIN dbo.ProductColours pc ON pc.id = v.colour_id WHERE pc.product_id = ?", product_id)}
        wanted = {(v["colour"], v["size"]): v for v in d["variants"]}
        for colour in d["colours"]:
            cid = colour_ids[colour["name"].lower()]
            for size in d["sizes"]:
                given = wanted.get((colour["name"].lower(), size), {})
                vid = have.get((cid, size))
                if vid is None:
                    sku = given.get("sku")
                    if sku and self.db.scalar("SELECT 1 FROM dbo.ProductVariants WHERE sku = ?", sku):
                        raise ApiError(409, f"The SKU {sku} is already used by another variant.", {"sku": "Already in use."})
                    sku = sku or self._new_sku(product_id, colour["name"], size)
                    self.db.execute(
                        "INSERT INTO dbo.ProductVariants (colour_id, size, sku, stock) VALUES (?, ?, ?, ?)",
                        cid, size, sku, given.get("stock") or 0)
                    continue
                if given:
                    self._update_variant(vid, stock=given.get("stock"), sku=given.get("sku"))

    def _new_sku(self, product_id: int, colour: str, size: str) -> str:
        base = f"MS-{product_id:03d}-{_sku_part(colour)}-{_sku_part(size)}"
        sku, n = base, 2
        while self.db.scalar("SELECT 1 FROM dbo.ProductVariants WHERE sku = ?", sku):
            sku, n = f"{base}-{n}", n + 1
        return sku

    def _update_variant(self, variant_id: int, *, stock=None, sku=None) -> None:
        if sku and self.db.scalar("SELECT 1 FROM dbo.ProductVariants WHERE sku = ? AND id <> ?", sku, variant_id):
            raise ApiError(409, f"The SKU {sku} is already used by another variant.", {"sku": "Already in use."})
        self.db.execute(
            "UPDATE dbo.ProductVariants SET stock = COALESCE(?, stock), sku = COALESCE(?, sku) WHERE id = ?",
            stock, sku, variant_id)

    def _save_collections(self, product_id: int, collection_ids: list[int]) -> None:
        id_list = ",".join(map(str, collection_ids))
        self.db.execute("DELETE FROM dbo.CollectionProducts WHERE product_id = ? AND collection_id NOT IN "
                   "(SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ',') WHERE value <> '')", product_id, id_list)
        for cid in collection_ids:
            self.db.execute(
                "INSERT INTO dbo.CollectionProducts (collection_id, product_id, sort_order) "
                "SELECT ?, ?, COALESCE(MAX(sort_order) + 1, 0) FROM dbo.CollectionProducts WHERE collection_id = ? "
                "HAVING NOT EXISTS (SELECT 1 FROM dbo.CollectionProducts WHERE collection_id = ? AND product_id = ?)",
                cid, product_id, cid, cid, product_id)

    def hide_or_show_product(self, product_id: int, is_active=None, is_new=None) -> None:
        with self.db.transaction():
            if is_active and not self.db.scalar(
                    "SELECT CASE WHEN EXISTS (SELECT 1 FROM dbo.ProductImages WHERE product_id = ?) OR EXISTS "
                    "(SELECT 1 FROM dbo.ColourImages i JOIN dbo.ProductColours pc ON pc.id = i.colour_id "
                    "WHERE pc.product_id = ?) THEN 1 END", product_id, product_id):
                if self.db.scalar("SELECT 1 FROM dbo.Products WHERE id = ?", product_id):
                    raise ApiError(409, NO_PICTURE, {"images": NO_PICTURE})
            if self.db.execute("UPDATE dbo.Products SET is_active = COALESCE(?, is_active), is_new = COALESCE(?, is_new) "
                          "WHERE id = ?", is_active, is_new, product_id) != 1:
                raise ApiError(404, NOT_FOUND)

    def delete_product(self, product_id: int) -> None:
        with self.db.transaction():
            if not self.db.scalar("SELECT 1 FROM dbo.Products WITH (UPDLOCK) WHERE id = ?", product_id):
                raise ApiError(404, NOT_FOUND)
            _forget_variants("pc.product_id = ?", product_id)
            self.db.execute("UPDATE dbo.OrderItems SET product_id = NULL WHERE product_id = ?", product_id)
            self.db.execute("DELETE FROM dbo.Products WHERE id = ?", product_id)
            forget_unused()

    def update_variant(self, variant_id: int, stock=None, sku=None) -> dict:
        with self.db.transaction():
            if not self.db.scalar("SELECT 1 FROM dbo.ProductVariants WITH (UPDLOCK) WHERE id = ?", variant_id):
                raise ApiError(404, "That variant doesn't exist.")
            self._update_variant(variant_id, stock=stock, sku=sku)
        v = self.db.one("SELECT v.id AS variant_id, pc.product_id, v.colour_id, pc.name AS colour, v.size, v.sku, v.stock "
                   "FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id WHERE v.id = ?",
                   variant_id)
        return {"id": v["variant_id"], "product_id": v["product_id"], "colour_id": v["colour_id"], "colour": v["colour"],
                "size": v["size"], "sku": v["sku"], "stock": v["stock"]}

    def apply_bulk_discount(self, b: dict) -> dict:
        f = Fields(b)
        target = text(b.get("target")).lower()
        if target not in ("category", "collection"):
            f.fail("target", "Use category or collection.")
        target_id = f.integer("id", 1, 2_000_000_000, required=True)
        discount_type = text(b.get("discount_type")).lower() or None
        discount_amount = f.money("discount_amount")
        check_discount(f, discount_type, discount_amount, None)
        f.check()
        if target == "category":
            exists = self.db.scalar("SELECT 1 FROM dbo.Categories WHERE id = ?", target_id)
            match = "p.category_id = ?"
        else:
            exists = self.db.scalar("SELECT 1 FROM dbo.Collections WHERE id = ?", target_id)
            match = "p.id IN (SELECT cp.product_id FROM dbo.CollectionProducts cp WHERE cp.collection_id = ?)"
        if not exists:
            raise ApiError(404, f"That {target} doesn't exist.")
        with self.db.transaction():
            if discount_type == "price":
                too_cheap = self.db.scalar(
                    f"SELECT COUNT(*) FROM dbo.Products p WHERE {match} AND (p.price <= ? OR EXISTS ("
                    "SELECT 1 FROM dbo.ProductColours pc WHERE pc.product_id = p.id AND pc.price_override <= ?))",
                    target_id, discount_amount, discount_amount)
                if too_cheap:
                    raise ApiError(400, f"{too_cheap} of these products cost {discount_amount} or less, "
                                        "so that discount would make them free.",
                                   {"discount_amount": "Use a smaller amount or a percentage."})
            updated = self.db.execute(f"UPDATE p SET discount_type = ?, discount_amount = ? FROM dbo.Products p WHERE {match}",
                                 discount_type, discount_amount, target_id)
        return {"target": target, "id": target_id, "discount_type": discount_type,
                "discount_amount": discount_amount, "updated": updated}
