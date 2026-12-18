from flask import current_app

from libs.NotificationLib import collection_drop
from libs.ResponseLib import ApiError
from utils.admin_util import Fields
from utils.picture_util import forget_unused, picture_id
from utils.validation_util import text, to_int


COLLECTION_GONE = "That collection doesn't exist."


class CollectionModel:
    def __init__(self):
        self.db = current_app.db

    def get_collections(self) -> list[dict]:
        rows = self.db.all("SELECT c.*, h.url AS hero_url, h.width AS hero_width, h.height AS hero_height FROM dbo.Collections c "
                      "JOIN dbo.Pictures h ON h.id = c.hero_picture_id ORDER BY c.sort_order, c.id")
        story, products = {r["id"]: [] for r in rows}, {r["id"]: [] for r in rows}
        for s in self.db.all("SELECT collection_id, paragraph FROM dbo.CollectionStory ORDER BY collection_id, sort_order"):
            story.setdefault(s["collection_id"], []).append(s["paragraph"])
        for p in self.db.all("SELECT collection_id, product_id FROM dbo.CollectionProducts ORDER BY collection_id, sort_order, product_id"):
            products.setdefault(p["collection_id"], []).append(p["product_id"])
        return [{
            "id": r["id"], "name": r["name"], "kicker": r["kicker"], "intro": r["intro"],
            "story": story[r["id"]],
            "hero": {"src": r["hero_url"], "alt": r["hero_alt"], "width": r["hero_width"], "height": r["hero_height"],
                     "fit_to_box": bool(r["hero_fit_to_box"])},
            "product_ids": products[r["id"]], "product_count": len(products[r["id"]]),
            "sort_order": r["sort_order"], "is_published": bool(r["is_published"]), "published_at": r["published_at"],
        } for r in rows]

    def get_collection(self, collection_id: int):
        return next((c for c in self.get_collections() if c["id"] == collection_id), None)

    def parse_collection(self, b: dict) -> dict:
        f = Fields(b)
        d = {"name": f.text("name", 120, required=True), "kicker": f.text("kicker", 120),
             "intro": f.text("intro", 600), "sort_order": f.integer("sort_order", -100000, 100000, 0),
             "is_published": f.boolean("is_published", True), "notify": f.boolean("notify", True)}
        hero = b.get("hero") if isinstance(b.get("hero"), dict) else {}
        hf = Fields(hero)
        d["hero"] = {"src": hf.text("src", 400, required=True), "alt": hf.text("alt", 300),
                     "width": hf.integer("width", 1, 20000, 1600), "height": hf.integer("height", 1, 20000, 1000),
                     "fit_to_box": hf.boolean("fit_to_box", False)}
        for k, v in hf.errors.items():
            f.fail(f"hero.{k}", v)
        raw_story = b.get("story") if isinstance(b.get("story"), list) else []
        d["story"] = [text(p) for p in raw_story[:20] if text(p)]
        if any(len(p) > 1000 for p in d["story"]):
            f.fail("story", "Keep each paragraph to 1000 characters or fewer.")
        raw_ids = b.get("product_ids") if isinstance(b.get("product_ids"), list) else []
        d["product_ids"] = list(dict.fromkeys(i for i in (to_int(x) for x in raw_ids[:500]) if i is not None))
        f.check()
        return d

    def create_collection(self, d: dict) -> dict:
        return self._save_collection(d)

    def update_collection(self, collection_id: int, d: dict) -> dict:
        return self._save_collection(d, collection_id)

    def _save_collection(self, d: dict, collection_id: int | None = None) -> dict:
        with self.db.transaction():
            was_published = False
            if collection_id is not None:
                current = self.db.one("SELECT is_published FROM dbo.Collections WITH (UPDLOCK) WHERE id = ?", collection_id)
                if not current:
                    raise ApiError(404, COLLECTION_GONE)
                was_published = bool(current["is_published"])
            if d["product_ids"]:
                found = self.db.scalar("SELECT COUNT(*) FROM dbo.Products WHERE id IN "
                                  "(SELECT CAST(value AS INT) FROM STRING_SPLIT(?, ','))", ",".join(map(str, d["product_ids"])))
                if found != len(d["product_ids"]):
                    raise ApiError(400, "Check the highlighted fields.", {"product_ids": "One of those products doesn't exist."})
            h = d["hero"]
            values = (d["name"], d["kicker"], d["intro"], picture_id(h["src"], h["width"], h["height"]), h["alt"],
                      1 if h["fit_to_box"] else 0, d["sort_order"], 1 if d["is_published"] else 0)
            if collection_id is None:
                collection_id = self.db.scalar(
                    "INSERT INTO dbo.Collections (name, kicker, intro, hero_picture_id, hero_alt, hero_fit_to_box, sort_order, is_published) "
                    "OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, ?, ?)", *values)
            elif self.db.execute(
                "UPDATE dbo.Collections SET name = ?, kicker = ?, intro = ?, hero_picture_id = ?, hero_alt = ?, hero_fit_to_box = ?, "
                "sort_order = ?, is_published = ? WHERE id = ?", *values, collection_id) != 1:
                raise ApiError(404, COLLECTION_GONE)
            forget_unused()
            notified = 0
            if d["is_published"] and not was_published:
                first = self.db.execute("UPDATE dbo.Collections SET published_at = SYSUTCDATETIME() "
                                   "WHERE id = ? AND published_at IS NULL", collection_id) == 1
                if first and d["notify"]:
                    notified = collection_drop(d["name"], collection_id, d["kicker"] or d["intro"])
            self.db.execute("DELETE FROM dbo.CollectionStory WHERE collection_id = ?", collection_id)
            for n, p in enumerate(d["story"]):
                self.db.execute("INSERT INTO dbo.CollectionStory (collection_id, sort_order, paragraph) VALUES (?, ?, ?)",
                           collection_id, n, p)
            self.db.execute("DELETE FROM dbo.CollectionProducts WHERE collection_id = ?", collection_id)
            for n, pid in enumerate(d["product_ids"]):
                self.db.execute("INSERT INTO dbo.CollectionProducts (collection_id, product_id, sort_order) VALUES (?, ?, ?)",
                           collection_id, pid, n)
        return {"id": collection_id, "notified": notified}

    def delete_collection(self, collection_id: int) -> None:
        with self.db.transaction():
            if self.db.execute("DELETE FROM dbo.Collections WHERE id = ?", collection_id) != 1:
                raise ApiError(404, COLLECTION_GONE)
            forget_unused()
