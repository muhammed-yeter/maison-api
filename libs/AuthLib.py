import uuid
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import g, request

from extensions import config
from database import db
from libs.ResponseLib import ApiError

SESSION_ENDED = "Your session has ended. Sign in again."
ADMINS_ONLY = "This needs an admin account."
BLOCKED = "This account has been blocked. Contact us if you think this is a mistake."


def _secret() -> str:
    if len(config.JWT_SECRET) < 32:
        raise RuntimeError("JWT_SECRET must be set to at least 32 characters (run stuffs/stuff_secret_key.py).")
    return config.JWT_SECRET


def open_session(user_id: int, remember: bool) -> dict:
    days = config.REMEMBER_DAYS if remember else config.SESSION_DAYS
    expires = datetime.now(timezone.utc).replace(microsecond=0) + timedelta(days=days)
    session_id = uuid.uuid4()
    db.execute("DELETE FROM dbo.UserSessions WHERE user_id = ? AND expires_at <= SYSUTCDATETIME()", user_id)
    db.execute(
        "INSERT INTO dbo.UserSessions (id, user_id, expires_at) VALUES (?, ?, ?)",
        str(session_id), user_id, expires.replace(tzinfo=None),
    )
    token = jwt.encode(
        {"sub": str(user_id), "jti": str(session_id), "iss": config.JWT_ISSUER,
         "iat": int(datetime.now(timezone.utc).timestamp()), "exp": int(expires.timestamp())},
        _secret(), algorithm="HS256",
    )
    return {"token": token, "expires_at": expires}


def close_session(session_id: str) -> None:
    db.execute("DELETE FROM dbo.UserSessions WHERE id = ?", session_id)


def _bearer() -> str | None:
    header = request.headers.get("Authorization", "")
    if header.lower().startswith("bearer "):
        token = header[7:].strip()
        return token or None
    return None


def _resolve(token: str):
    try:
        claims = jwt.decode(token, _secret(), algorithms=["HS256"], issuer=config.JWT_ISSUER,
                            options={"require": ["sub", "jti", "exp"]})
        user_id = int(claims["sub"])
        session_id = str(uuid.UUID(claims["jti"]))
    except (jwt.PyJWTError, ValueError, TypeError):
        return None
    row = db.one(
        "SELECT s.user_id FROM dbo.UserSessions s JOIN dbo.Users u ON u.id = s.user_id "
        "WHERE s.id = ? AND s.user_id = ? AND s.expires_at > SYSUTCDATETIME() AND u.is_blocked = 0",
        session_id, user_id,
    )
    return (user_id, session_id) if row else None


def load_user():
    g.user_id = None
    g.session_id = None
    token = _bearer()
    g.sent_token = token is not None
    if token:
        found = _resolve(token)
        if found:
            g.user_id, g.session_id = found


def jwt_required(optional: bool = False):
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            load_user()
            if g.user_id is None and not optional:
                raise ApiError(401, SESSION_ENDED)
            return fn(*args, **kwargs)
        return wrapper
    return decorator


def get_jwt_identity():
    return g.get("user_id")


def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        load_user()
        if g.user_id is None:
            raise ApiError(401, SESSION_ENDED)
        admin = db.one("SELECT first_name, last_name, role FROM dbo.Users WHERE id = ?", g.user_id)
        if not admin or admin["role"] != "admin":
            raise ApiError(403, ADMINS_ONLY)
        g.admin_name = f"{admin['first_name']} {admin['last_name']}".strip()
        return fn(*args, **kwargs)
    return wrapper
