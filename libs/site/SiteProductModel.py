from flask import current_app

from utils.price_util import final_price, final_price_sql
from libs.site.SiteSettingsModel import SiteSettingsModel

FINAL = final_price_sql("p.price")

SORTS = {
    "price-asc": f"{FINAL} ASC, p.id ASC",
    "price-desc": f"{FINAL} DESC, p.id ASC",
    "rating": "(SELECT r.rating FROM dbo.ProductRatings r WHERE r.product_id = p.id) DESC, p.id ASC",
    "new": "p.is_new DESC, p.id DESC",
}
DEFAULT_SORT = "p.id ASC"

COLLECTION_SELECT = (
    "SELECT c.*, h.url AS hero_url, h.width AS hero_width, h.height AS hero_height "
    "FROM dbo.Collections c JOIN dbo.Pictures h ON h.id = c.hero_picture_id "
)


def _like(word: str) -> str:
    escaped = word.replace("[", "[[]").replace("%", "[%]").replace("_", "[_]")
    return f"%{escaped}%"


class SiteProductModel:
    def __init__(self):
        self.db = current_app.db

    def get_products(self, *, category=None, gender=None, q=None, sale=False, size=None, colour=None,
               min_price=None, max_price=None, sort=None, page=1, page_size=48) -> dict:
        where = ["p.is_active = 1"]
        params: list = []
        if category:
            where.append("p.category_id = ?")
            params.append(category)
        if gender:
            where.append("(p.gender = ? OR p.gender = N'unisex')")
            params.append(gender)
        if sale:
            where.append("p.discount_type IS NOT NULL")
        if min_price is not None:
            where.append(f"{FINAL} >= ?")
            params.append(min_price)
        if max_price is not None:
            where.append(f"{FINAL} < ?")
            params.append(max_price)
        if colour:
            where.append("EXISTS (SELECT 1 FROM dbo.ProductColours pc WHERE pc.product_id = p.id AND pc.name = ?)")
            params.append(colour)
        if size:
            sql = ("EXISTS (SELECT 1 FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id "
                   "WHERE pc.product_id = p.id AND v.size = ? AND v.stock > 0")
            params.append(size)
            if colour:
                sql += " AND pc.name = ?"
                params.append(colour)
            where.append(sql + ")")
        for word in (q or "").split()[:8]:
            pattern = _like(word)
            where.append(
                "(p.name LIKE ? OR c.name LIKE ? OR p.description LIKE ? OR EXISTS "
                "(SELECT 1 FROM dbo.ProductColours pc WHERE pc.product_id = p.id AND pc.name LIKE ?))"
            )
            params += [pattern] * 4

        order_by = SORTS.get(sort or "", DEFAULT_SORT)
        offset = (page - 1) * page_size
        rows = self.db.all(
            f"SELECT p.id AS product_id, COUNT(*) OVER () AS total "
            f"FROM dbo.Products p JOIN dbo.Categories c ON c.id = p.category_id "
            f"WHERE {' AND '.join(where)} ORDER BY {order_by} "
            f"OFFSET ? ROWS FETCH NEXT ? ROWS ONLY",
            *params, offset, page_size,
        )
        total = rows[0]["total"] if rows else (
            self.db.scalar(
                f"SELECT COUNT(*) FROM dbo.Products p JOIN dbo.Categories c ON c.id = p.category_id "
                f"WHERE {' AND '.join(where)}", *params,
            ) if page > 1 else 0
        )
        ids = [r["product_id"] for r in rows]
        return {"items": self.get_products_by_ids(ids), "total": total, "page": page, "page_size": page_size}

    def get_product(self, product_id: int):
        items = self.get_products_by_ids([product_id])
        return items[0] if items else None

    def get_products_by_ids(self, ids: list[int]) -> list[dict]:
        if not ids:
            return []
        id_list = ",".join(str(int(i)) for i in ids)
        in_ids = "(SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ','))"

        products = self.db.all(
            "SELECT p.id AS product_id, p.name, p.category_id, p.gender, p.price, p.discount_type, p.discount_amount, "
            "p.description, p.care, pr.rating, p.is_new "
            f"FROM dbo.Products p JOIN dbo.Categories c ON c.id = p.category_id "
            f"JOIN dbo.ProductRatings pr ON pr.product_id = p.id "
            f"WHERE p.is_active = 1 AND p.id IN {in_ids}", id_list,
        )
        by_id = {p["product_id"]: p for p in products}
        if not by_id:
            return []

        sizes, colours, images, details, reviews, collections = ({pid: [] for pid in by_id} for _ in range(6))
        for r in self.db.all(f"SELECT product_id, size FROM dbo.ProductSizes WHERE product_id IN {in_ids} ORDER BY product_id, sort_order", id_list):
            sizes[r["product_id"]].append(r["size"])
        colour_rows = self.db.all(
            f"SELECT id AS colour_id, product_id, name, hex, is_main, price_override FROM dbo.ProductColours "
            f"WHERE product_id IN {in_ids} ORDER BY product_id, is_main DESC, sort_order", id_list,
        )
        stock = {}
        for r in self.db.all(f"SELECT v.colour_id, v.size, v.stock FROM dbo.ProductVariants v JOIN dbo.ProductColours pc ON pc.id = v.colour_id "
                        f"WHERE pc.product_id IN {in_ids}", id_list):
            stock[(r["colour_id"], r["size"])] = r["stock"]
        for r in colour_rows:
            colours[r["product_id"]].append(r)
        colour_images: dict[int, list] = {}
        for r in self.db.all(f"SELECT i.product_id, x.url, i.alt, x.width, x.height, i.fit_to_box FROM dbo.ProductImages i "
                        f"JOIN dbo.Pictures x ON x.id = i.picture_id "
                        f"WHERE i.product_id IN {in_ids} ORDER BY i.product_id, i.sort_order, i.id", id_list):
            images[r["product_id"]].append({"src": r["url"], "alt": r["alt"], "width": r["width"], "height": r["height"],
                                             "fit_to_box": bool(r["fit_to_box"])})
        for r in self.db.all(f"SELECT i.colour_id, x.url, i.alt, x.width, x.height, i.fit_to_box FROM dbo.ColourImages i "
                        f"JOIN dbo.Pictures x ON x.id = i.picture_id "
                        f"JOIN dbo.ProductColours pc ON pc.id = i.colour_id "
                        f"WHERE pc.product_id IN {in_ids} ORDER BY i.colour_id, i.sort_order, i.id", id_list):
            colour_images.setdefault(r["colour_id"], []).append(
                {"src": r["url"], "alt": r["alt"], "width": r["width"], "height": r["height"], "fit_to_box": bool(r["fit_to_box"])})
        for r in self.db.all(f"SELECT product_id, text FROM dbo.ProductDetails WHERE product_id IN {in_ids} ORDER BY product_id, sort_order", id_list):
            details[r["product_id"]].append(r["text"])
        for r in self.db.all(
            f"SELECT product_id, author, rating, title, body, CAST(created_at AS DATE) AS review_date FROM dbo.ProductReviews "
            f"WHERE product_id IN {in_ids} AND status = N'approved' ORDER BY product_id, created_at, id", id_list,
        ):
            reviews[r["product_id"]].append({"author": r["author"], "rating": r["rating"], "title": r["title"],
                                            "body": r["body"], "date": r["review_date"]})
        for r in self.db.all(
            f"SELECT cp.product_id, c.id AS collection_id FROM dbo.CollectionProducts cp JOIN dbo.Collections c ON c.id = cp.collection_id "
            f"WHERE cp.product_id IN {in_ids} AND c.is_published = 1 ORDER BY cp.product_id, c.sort_order", id_list,
        ):
            collections[r["product_id"]].append(r["collection_id"])

        low_at = SiteSettingsModel().get_row()["low_stock_at"]
        out = []
        for pid in ids:
            p = by_id.get(pid)
            if not p or not colours[pid]:
                continue
            made_in = sizes[pid]

            def sold_out(colour_id):
                return [s for s in made_in if stock.get((colour_id, s), 0) <= 0]

            def few_left(colour_id):
                if not low_at:
                    return {}
                return {s: stock[(colour_id, s)] for s in made_in if 0 < stock.get((colour_id, s), 0) <= low_at}

            main, *others = colours[pid]
            main_images = colour_images.get(main["colour_id"]) or images[pid] or next(
                (colour_images[c["colour_id"]] for c in others if colour_images.get(c["colour_id"])), [])
            item = {
                "id": pid, "name": p["name"], "category_id": p["category_id"], "gender": p["gender"],
                "price": p["price"], "discount_type": p["discount_type"], "discount_amount": p["discount_amount"],
                "final_price": final_price(p["price"], p["discount_type"], p["discount_amount"]),
                "colour": {"name": main["name"], "hex": main["hex"]},
                "sizes": made_in, "sold_out": sold_out(main["colour_id"]), "few_left": few_left(main["colour_id"]),
                "images": main_images, "description": p["description"], "details": details[pid], "care": p["care"],
                "collections": collections[pid], "rating": p["rating"], "reviews": reviews[pid],
            }
            if others:
                item["variants"] = []
                for c in others:
                    v = {"name": c["name"], "hex": c["hex"], "sold_out": sold_out(c["colour_id"]),
                         "few_left": few_left(c["colour_id"])}
                    if c["price_override"] is not None:
                        v["price"] = c["price_override"]
                        v["final_price"] = final_price(c["price_override"], p["discount_type"], p["discount_amount"])
                    if colour_images.get(c["colour_id"]):
                        v["images"] = colour_images[c["colour_id"]]
                    item["variants"].append(v)
            if p["is_new"]:
                item["is_new"] = True
            out.append(item)
        return out

    def find_variant(self, product_id: int, colour: str, size: str, lock: bool = False):
        hint = "WITH (UPDLOCK, ROWLOCK)" if lock else ""
        return self.db.one(
            "SELECT p.id AS product_id, p.name, pc.id AS colour_id, pc.name AS colour, "
            "CAST(CASE WHEN ps.size IS NULL THEN 0 ELSE 1 END AS BIT) AS size_offered, "
            "ps.size, v.id AS variant_id, v.sku, v.stock, COALESCE(pc.price_override, p.price) AS base_price, "
            f"{final_price_sql('COALESCE(pc.price_override, p.price)')} AS unit_price, "
            "COALESCE((SELECT TOP 1 x.url FROM dbo.ColourImages i JOIN dbo.Pictures x ON x.id = i.picture_id "
            "   WHERE i.colour_id = pc.id ORDER BY i.sort_order, i.id), "
            "  (SELECT TOP 1 x.url FROM dbo.ProductImages i JOIN dbo.Pictures x ON x.id = i.picture_id "
            "   WHERE i.product_id = p.id ORDER BY i.sort_order, i.id)) AS image, "
            "COALESCE((SELECT TOP 1 i.fit_to_box FROM dbo.ColourImages i "
            "   WHERE i.colour_id = pc.id ORDER BY i.sort_order, i.id), "
            "  (SELECT TOP 1 i.fit_to_box FROM dbo.ProductImages i "
            "   WHERE i.product_id = p.id ORDER BY i.sort_order, i.id), 0) AS image_fit_to_box "
            "FROM dbo.Products p "
            "LEFT JOIN dbo.ProductColours pc ON pc.product_id = p.id AND pc.name = ? "
            "LEFT JOIN dbo.ProductSizes ps ON ps.product_id = p.id AND ps.size = ? "
            f"LEFT JOIN dbo.ProductVariants v {hint} ON v.colour_id = pc.id AND v.size = ? "
            "WHERE p.id = ? AND p.is_active = 1",
            colour, size, size, product_id,
        )

    def get_categories(self) -> list[dict]:
        return [
            {"id": r["id"], "name": r["name"], "blurb": r["blurb"]}
            for r in self.db.all("SELECT id, name, blurb FROM dbo.Categories ORDER BY sort_order, id")
        ]

    def get_collections(self, collection_id: int | None = None) -> list[dict]:
        if collection_id is None:
            rows = self.db.all(COLLECTION_SELECT + "WHERE c.is_published = 1 ORDER BY c.sort_order, c.id")
        else:
            rows = self.db.all(COLLECTION_SELECT + "WHERE c.id = ? AND c.is_published = 1", collection_id)
        if not rows:
            return []
        story = {r["id"]: [] for r in rows}
        products = {r["id"]: [] for r in rows}
        for s in self.db.all("SELECT collection_id, paragraph FROM dbo.CollectionStory ORDER BY collection_id, sort_order"):
            if s["collection_id"] in story:
                story[s["collection_id"]].append(s["paragraph"])
        for cp in self.db.all(
            "SELECT cp.collection_id, cp.product_id FROM dbo.CollectionProducts cp "
            "JOIN dbo.Products p ON p.id = cp.product_id AND p.is_active = 1 ORDER BY cp.collection_id, cp.sort_order"
        ):
            if cp["collection_id"] in products:
                products[cp["collection_id"]].append(cp["product_id"])
        return [{
            "id": r["id"], "name": r["name"], "kicker": r["kicker"], "intro": r["intro"],
            "story": story[r["id"]],
            "hero": {"src": r["hero_url"], "alt": r["hero_alt"], "width": r["hero_width"], "height": r["hero_height"],
                     "fit_to_box": bool(r["hero_fit_to_box"])},
            "product_ids": products[r["id"]],
        } for r in rows]
