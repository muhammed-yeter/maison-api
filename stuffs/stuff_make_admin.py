import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import app  # noqa: E402
from database import db  # noqa: E402

args = [a for a in sys.argv[1:] if a != "--remove"]
if len(args) != 1 or "@" not in args[0]:
    sys.exit("Usage: python stuffs/stuff_make_admin.py <email> [--remove]")
email = args[0].strip().lower()
role = "customer" if "--remove" in sys.argv[1:] else "admin"

with app.app_context():
    with db.transaction():
        user = db.one("SELECT id AS user_id, role FROM dbo.Users WHERE email = ?", email)
        if not user:
            sys.exit(f"No account uses {email}. Sign up on the shop first, then run this again.")
        if role == "customer" and user["role"] == "admin" and \
                db.scalar("SELECT COUNT(*) FROM dbo.Users WHERE role = N'admin'") == 1:
            sys.exit(f"{email} is the only admin. Make another account an admin first.")
        db.execute("UPDATE dbo.Users SET role = ?, updated_at = SYSUTCDATETIME() WHERE id = ?", role, user["user_id"])
    print(f"{email} is now {'an admin' if role == 'admin' else 'a customer'}.")
