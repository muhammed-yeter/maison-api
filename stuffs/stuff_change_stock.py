import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402
from database import db  # noqa: E402

if len(sys.argv) != 3 or not sys.argv[2].isdigit():
    sys.exit("Usage: python stuffs/stuff_change_stock.py <SKU> <stock>")

with app.app_context():
    with db.transaction():
        changed = db.execute("UPDATE dbo.ProductVariants SET stock = ? WHERE sku = ?", int(sys.argv[2]), sys.argv[1])
    print(f"Updated {changed} variant(s).")
