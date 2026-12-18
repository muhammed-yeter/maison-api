from flask import current_app

from libs.ResponseLib import ApiError
from utils.admin_util import like


REVIEW_STATUSES = ("pending", "approved", "hidden")


class ReviewModel:
    def __init__(self):
        self.db = current_app.db

    def get_reviews(self, *, status=None, q=None, skip=0, limit=20) -> dict:
        where, params = [], []
        for word in (q or "").split()[:6]:
            pattern = like(word)
            where.append("(r.title LIKE ? OR r.body LIKE ? OR r.author LIKE ? OR p.name LIKE ? OR u.email LIKE ?)")
            params += [pattern] * 5
        base = ("WHERE " + " AND ".join(where)) if where else ""
        counts = {s: 0 for s in REVIEW_STATUSES}
        for r in self.db.all(f"SELECT r.status, COUNT(*) AS N FROM dbo.ProductReviews r "
                        f"JOIN dbo.Products p ON p.id = r.product_id "
                        f"LEFT JOIN dbo.Users u ON u.id = r.user_id {base} GROUP BY r.status", *params):
            counts[r["status"]] = r["N"]
        if status:
            where.append("r.status = ?")
            params.append(status)
        sql_where = ("WHERE " + " AND ".join(where)) if where else ""
        rows = self.db.all(
            "SELECT r.id AS review_id, r.product_id, p.name AS product, r.author, r.rating, r.title, r.body, r.status, "
            "  r.created_at, r.user_id, u.email, "
            "  (SELECT TOP 1 x.url FROM dbo.ProductImages i JOIN dbo.Pictures x ON x.id = i.picture_id "
            "   WHERE i.product_id = p.id ORDER BY i.sort_order, i.id) AS image, "
            "  (SELECT TOP 1 i.fit_to_box FROM dbo.ProductImages i "
            "   WHERE i.product_id = p.id ORDER BY i.sort_order, i.id) AS image_fit, "
            "  COUNT(*) OVER () AS total "
            f"FROM dbo.ProductReviews r JOIN dbo.Products p ON p.id = r.product_id "
            f"LEFT JOIN dbo.Users u ON u.id = r.user_id {sql_where} "
            "ORDER BY CASE r.status WHEN N'pending' THEN 0 ELSE 1 END, r.created_at DESC, r.id DESC "
            "OFFSET ? ROWS FETCH NEXT ? ROWS ONLY", *params, skip, limit)
        return {
            "items": [{"id": r["review_id"], "product_id": r["product_id"], "product_name": r["product"],
                       "product_image": r["image"], "product_image_fit_to_box": bool(r["image_fit"]), "author": r["author"], "rating": r["rating"], "title": r["title"],
                       "body": r["body"], "status": r["status"], "date": r["created_at"].date(), "created_at": r["created_at"],
                       "user_id": r["user_id"], "email": r["email"]} for r in rows],
            "total": rows[0]["total"] if rows else 0, "skip": skip, "limit": limit, "status_counts": counts,
        }

    def change_review_status(self, review_id: int, status: str) -> None:
        with self.db.transaction():
            product_id = self.db.scalar("SELECT product_id FROM dbo.ProductReviews WITH (UPDLOCK) WHERE id = ?", review_id)
            if product_id is None:
                raise ApiError(404, "That review doesn't exist.")
            self.db.execute("UPDATE dbo.ProductReviews SET status = ? WHERE id = ?", status, review_id)

    def delete_review(self, review_id: int) -> None:
        with self.db.transaction():
            product_id = self.db.scalar("SELECT product_id FROM dbo.ProductReviews WITH (UPDLOCK) WHERE id = ?", review_id)
            if product_id is None:
                raise ApiError(404, "That review doesn't exist.")
            self.db.execute("DELETE FROM dbo.ProductReviews WHERE id = ?", review_id)
