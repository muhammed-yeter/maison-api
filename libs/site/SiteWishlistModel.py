from flask import current_app

from libs.ResponseLib import ApiError


class SiteWishlistModel:
    def __init__(self):
        self.db = current_app.db

    def get_wishlist(self, user_id: int) -> dict:
        rows = self.db.all(
            "SELECT w.product_id, w.added_at FROM dbo.WishlistItems w JOIN dbo.Products p ON p.id = w.product_id "
            "WHERE w.user_id = ? AND p.is_active = 1 ORDER BY w.added_at DESC, w.product_id DESC",
            user_id,
        )
        return {"items": [{"product_id": r["product_id"], "added_at": r["added_at"]} for r in rows]}

    def _exists(self, product_id: int) -> bool:
        return self.db.scalar("SELECT 1 FROM dbo.Products WHERE id = ? AND is_active = 1", product_id) is not None

    def add_item(self, user_id: int, product_id: int) -> None:
        with self.db.transaction():
            if not self._exists(product_id):
                raise ApiError(404, "We couldn't find that piece.")
            self.db.execute("DELETE FROM dbo.WishlistItems WHERE user_id = ? AND product_id = ?", user_id, product_id)
            self.db.execute("INSERT INTO dbo.WishlistItems (user_id, product_id) VALUES (?, ?)", user_id, product_id)

    def remove_item(self, user_id: int, product_id: int) -> None:
        with self.db.transaction():
            self.db.execute("DELETE FROM dbo.WishlistItems WHERE user_id = ? AND product_id = ?", user_id, product_id)

    def merge_wishlist(self, user_id: int, product_ids: list) -> None:
        with self.db.transaction():
            for raw in product_ids[:200]:
                try:
                    pid = int(raw)
                except (TypeError, ValueError):
                    continue
                if self._exists(pid):
                    self.db.execute(
                        "IF NOT EXISTS (SELECT 1 FROM dbo.WishlistItems WITH (UPDLOCK, HOLDLOCK) WHERE user_id = ? AND product_id = ?) "
                        "INSERT INTO dbo.WishlistItems (user_id, product_id) VALUES (?, ?)",
                        user_id, pid, user_id, pid,
                    )
