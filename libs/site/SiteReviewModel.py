from flask import current_app

from libs.ResponseLib import ApiError

NOT_BOUGHT = "You can review a piece once an order with it has been delivered."


def _review_dto(r: dict) -> dict:
    return {"id": r["id"], "rating": r["rating"], "title": r["title"], "body": r["body"],
            "status": r["status"], "date": r["created_at"].date()}


class SiteReviewModel:
    def __init__(self):
        self.db = current_app.db

    def _bought(self, user_id: int, product_id: int) -> bool:
        return self.db.scalar(
            "SELECT TOP 1 1 FROM dbo.Orders o JOIN dbo.OrderItems i ON i.order_id = o.id "
            "WHERE o.user_id = ? AND o.status = N'delivered' AND i.product_id = ?", user_id, product_id) is not None

    def get_my_review(self, user_id: int, product_id: int) -> dict:
        if not self.db.scalar("SELECT 1 FROM dbo.Products WHERE id = ? AND is_active = 1", product_id):
            raise ApiError(404, "We couldn't find that piece.")
        r = self.db.one("SELECT * FROM dbo.ProductReviews WHERE product_id = ? AND user_id = ?", product_id, user_id)
        if r:
            return {"can_review": False, "reason": "You've reviewed this piece.", "review": _review_dto(r)}
        if not self._bought(user_id, product_id):
            return {"can_review": False, "reason": NOT_BOUGHT, "review": None}
        return {"can_review": True, "reason": "", "review": None}

    def create_review(self, user_id: int, product_id: int, rating: int, title: str, body: str) -> dict:
        with self.db.transaction():
            if not self.db.scalar("SELECT 1 FROM dbo.Products WHERE id = ? AND is_active = 1", product_id):
                raise ApiError(404, "We couldn't find that piece.")
            if self.db.scalar("SELECT 1 FROM dbo.ProductReviews WITH (UPDLOCK, HOLDLOCK) WHERE product_id = ? AND user_id = ?",
                         product_id, user_id):
                raise ApiError(409, "You've already reviewed this piece.")
            if not self._bought(user_id, product_id):
                raise ApiError(403, NOT_BOUGHT)
            u = self.db.one("SELECT first_name, last_name FROM dbo.Users WHERE id = ?", user_id)
            author = (u["first_name"].strip() + (f" {u['last_name'].strip()[:1]}." if u["last_name"].strip() else ""))[:80]
            review_id = self.db.scalar(
                "INSERT INTO dbo.ProductReviews (product_id, user_id, author, rating, title, body, status) "
                "OUTPUT INSERTED.id VALUES (?, ?, ?, ?, ?, ?, N'pending')",
                product_id, user_id, author, rating, title, body)
            return _review_dto(self.db.one("SELECT * FROM dbo.ProductReviews WHERE id = ?", review_id))
