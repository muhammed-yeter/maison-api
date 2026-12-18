from datetime import date, datetime, timezone
from decimal import Decimal

from flask import jsonify


class ApiError(Exception):

    def __init__(self, code: int, message: str, errors: dict | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.errors = errors


def to_json(value):
    if isinstance(value, Decimal):
        return float(round(value, 2))
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, dict):
        return {k: to_json(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [to_json(v) for v in value]
    return value


def success_response(data=None, code: int = 200, message: str | None = None):
    body = {"status": True, "data": to_json(data)}
    if message:
        body["message"] = message
    return jsonify(body), code


def error_response(message: str, err_code: int = 400, errors: dict | None = None):
    body = {"status": False, "message": message}
    if errors:
        body["errors"] = errors
    return jsonify(body), err_code
