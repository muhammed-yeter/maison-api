from flask import current_app

from libs.ResponseLib import ApiError
from utils.admin_util import Fields


CATEGORY_GONE = "That category doesn't exist."


class CategoryModel:
    def __init__(self):
        self.db = current_app.db

    def get_categories(self) -> list[dict]:
        return [{
            "id": r["id"], "name": r["name"], "blurb": r["blurb"],
            "sort_order": r["sort_order"], "product_count": r["products"],
        } for r in self.db.all(
            "SELECT c.*, (SELECT COUNT(*) FROM dbo.Products p WHERE p.category_id = c.id) AS products "
            "FROM dbo.Categories c ORDER BY c.sort_order, c.id"
        )]

    def get_category(self, category_id: int):
        return next((c for c in self.get_categories() if c["id"] == category_id), None)

    def parse_category(self, b: dict) -> dict:
        f = Fields(b)
        d = {"name": f.text("name", 80, required=True), "blurb": f.text("blurb", 400),
             "sort_order": f.integer("sort_order", -100000, 100000, 0)}
        f.check()
        return d

    def create_category(self, d: dict) -> int:
        return self._save_category(d)

    def update_category(self, category_id: int, d: dict) -> int:
        return self._save_category(d, category_id)

    def _save_category(self, d: dict, category_id: int | None = None) -> int:
        with self.db.transaction():
            values = (d["name"], d["blurb"], d["sort_order"])
            if category_id is None:
                return self.db.scalar("INSERT INTO dbo.Categories (name, blurb, sort_order) "
                                 "OUTPUT INSERTED.id VALUES (?, ?, ?)", *values)
            if self.db.execute("UPDATE dbo.Categories SET name = ?, blurb = ?, sort_order = ? "
                          "WHERE id = ?", *values, category_id) != 1:
                raise ApiError(404, CATEGORY_GONE)
            return category_id

    def delete_category(self, category_id: int) -> None:
        with self.db.transaction():
            used = self.db.scalar("SELECT COUNT(*) FROM dbo.Products WHERE category_id = ?", category_id)
            if used:
                raise ApiError(409, f"{used} product{'s' if used != 1 else ''} still use this category. "
                                    "Move them to another category first.")
            if self.db.execute("DELETE FROM dbo.Categories WHERE id = ?", category_id) != 1:
                raise ApiError(404, CATEGORY_GONE)
