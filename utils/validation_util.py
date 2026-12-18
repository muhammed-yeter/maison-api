import re

from flask import request

from libs.ResponseLib import ApiError

EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


def body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def text(value, limit: int | None = None) -> str:
    s = "" if value is None else str(value).strip()
    return s[:limit] if limit else s


def norm_email(value) -> str:
    return text(value).lower()


def is_email(value: str) -> bool:
    return bool(EMAIL_RE.match(value or "")) and len(value) <= 254


def require_email(value, message: str = "Enter a valid email address.") -> str:
    email = norm_email(value)
    if not is_email(email):
        raise ApiError(400, message, {"email": message})
    return email


def to_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        try:
            return int(float(value))
        except (TypeError, ValueError):
            return default


def to_number(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def require_int(value, field: str, message: str, code: int = 400) -> int:
    number = to_int(value)
    if number is None or isinstance(value, bool):
        raise ApiError(code, message, {field: "Required."})
    return number
