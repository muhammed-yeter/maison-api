from flask import current_app
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from libs.site.SiteSettingsModel import SiteSettingsModel

ZERO = Decimal("0.00")


def _change(now, before):
    now, before = Decimal(now or 0), Decimal(before or 0)
    if before == 0:
        return None
    return float(round((now - before) / before * 100, 1))


class DashboardModel:
    def __init__(self):
        self.db = current_app.db

    def get_dashboard(self, days: int, low_stock: int) -> dict:
        today = datetime.now(timezone.utc).date()
        start_day = today - timedelta(days=days - 1)
        start = datetime.combine(start_day, time.min)
        prev_start = start - timedelta(days=days)

        money = self.db.one(
            "SELECT "
            "  SUM(CASE WHEN placed_at >= ? THEN total END) AS revenue, "
            "  COUNT(CASE WHEN placed_at >= ? THEN 1 END) AS orders, "
            "  SUM(CASE WHEN placed_at >= ? AND placed_at < ? THEN total END) AS prev_revenue, "
            "  COUNT(CASE WHEN placed_at >= ? AND placed_at < ? THEN 1 END) AS prev_orders, "
            "  COUNT(DISTINCT CASE WHEN placed_at >= ? THEN email END) AS active_customers, "
            "  SUM(total) AS all_revenue, COUNT(*) AS all_orders "
            "FROM dbo.OrdersWithTotals WHERE status <> N'cancelled'",
            start, start, prev_start, start, prev_start, start, start,
        )
        revenue = money["revenue"] or ZERO
        orders = money["orders"] or 0

        by_status = {s: 0 for s in ("pending", "processing", "shipped", "delivered", "cancelled")}
        for r in self.db.all("SELECT status, COUNT(*) AS N FROM dbo.Orders GROUP BY status"):
            by_status[r["status"]] = r["N"]

        people = self.db.one(
            "SELECT COUNT(*) AS total, COUNT(CASE WHEN created_at >= ? THEN 1 END) AS new "
            "FROM dbo.Users WHERE role = N'customer'", start,
        )

        low_rows = self.db.all(
            "SELECT v.id AS variant_id, pc.product_id, p.name, p.is_active, pc.name AS colour, v.size, v.sku, v.stock, "
            "  COUNT(*) OVER () AS total "
            "FROM dbo.ProductVariants v "
            "JOIN dbo.ProductColours pc ON pc.id = v.colour_id "
            "JOIN dbo.Products p ON p.id = pc.product_id "
            "WHERE v.stock <= ? AND p.is_active = 1 "
            "ORDER BY v.stock, p.name, pc.sort_order, v.id "
            "OFFSET 0 ROWS FETCH NEXT 20 ROWS ONLY", low_stock,
        )

        recent = self.db.all(
            "SELECT TOP 8 o.order_number, o.placed_at, o.email, o.ship_first_name, o.ship_last_name, o.total, o.currency, "
            "  o.status, (SELECT SUM(quantity) FROM dbo.OrderItems i WHERE i.order_id = o.id) AS items "
            "FROM dbo.OrdersWithTotals o ORDER BY o.placed_at DESC, o.id DESC"
        )

        top = self.db.all(
            "SELECT TOP 5 i.product_id, MAX(i.product_name) AS name, MAX(i.image_url) AS image, "
            "  MAX(CAST(i.image_fit_to_box AS INT)) AS image_fit, "
            "  SUM(i.quantity) AS units, SUM(i.line_total) AS revenue "
            "FROM dbo.OrderItems i JOIN dbo.Orders o ON o.id = i.order_id "
            "WHERE o.status <> N'cancelled' AND o.placed_at >= ? AND i.product_id IS NOT NULL "
            "GROUP BY i.product_id ORDER BY SUM(i.quantity) DESC, SUM(i.line_total) DESC, i.product_id", start,
        )

        daily = {
            r["day"]: r for r in self.db.all(
                "SELECT CAST(placed_at AS DATE) AS day, SUM(total) AS revenue, COUNT(*) AS orders "
                "FROM dbo.OrdersWithTotals WHERE status <> N'cancelled' AND placed_at >= ? "
                "GROUP BY CAST(placed_at AS DATE)", start,
            )
        }
        sales = []
        for n in range(days):
            d: date = start_day + timedelta(days=n)
            row = daily.get(d)
            sales.append({"date": d, "revenue": row["revenue"] if row else ZERO, "orders": row["orders"] if row else 0})

        return {
            "period": {"days": days, "from": start, "currency": SiteSettingsModel().get_settings()["currency"]},
            "revenue": {"period": revenue, "previous": money["prev_revenue"] or ZERO, "all_time": money["all_revenue"] or ZERO,
                        "change": _change(revenue, money["prev_revenue"])},
            "orders": {"period": orders, "previous": money["prev_orders"] or 0, "all_time": money["all_orders"] or 0,
                       "change": _change(orders, money["prev_orders"]), "by_status": by_status},
            "average_order_value": (revenue / orders).quantize(Decimal("0.01")) if orders else ZERO,
            "customers": {"total": people["total"], "new": people["new"], "active": money["active_customers"] or 0},
            "low_stock": {
                "threshold": low_stock,
                "count": low_rows[0]["total"] if low_rows else 0,
                "items": [{
                    "variant_id": r["variant_id"], "product_id": r["product_id"], "name": r["name"], "colour": r["colour"],
                    "size": r["size"], "sku": r["sku"], "stock": r["stock"],
                } for r in low_rows],
            },
            "recent_orders": [{
                "number": r["order_number"], "placed_at": r["placed_at"], "email": r["email"],
                "customer_name": f"{r['ship_first_name']} {r['ship_last_name']}".strip(), "item_count": r["items"] or 0,
                "total": r["total"], "currency": (r["currency"] or "").strip(), "status": r["status"],
            } for r in recent],
            "top_products": [{
                "product_id": r["product_id"], "name": r["name"], "image": r["image"], "image_fit_to_box": bool(r["image_fit"]), "units": r["units"], "revenue": r["revenue"],
            } for r in top],
            "sales_by_day": sales,
            "open_messages": self.db.scalar("SELECT COUNT(*) FROM dbo.ContactForms WHERE status = N'open'") or 0,
            "pending_reviews": self.db.scalar("SELECT COUNT(*) FROM dbo.ProductReviews WHERE status = N'pending'") or 0,
            "customer_cancellations": self.db.scalar(
                "SELECT COUNT(DISTINCT h.order_id) FROM dbo.OrderStatusHistory h JOIN dbo.Orders o ON o.id = h.order_id "
                "WHERE h.status = N'cancelled' AND h.changed_by_user_id = o.user_id AND h.changed_at >= ?", start) or 0,
        }
