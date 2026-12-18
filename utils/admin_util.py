import re
from decimal import Decimal, InvalidOperation

from flask import request

from libs.ResponseLib import ApiError
from utils.validation_util import text, to_int

HEX_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
MAX_MONEY = Decimal("99999999.99")
CENTS = Decimal("0.01")


def paging(default_limit: int = 20, max_limit: int = 100) -> tuple[int, int]:
    skip = to_int(request.args.get("skip"), 0) or 0
    limit = to_int(request.args.get("limit"), default_limit) or default_limit
    return max(0, skip), max(1, min(max_limit, limit))


def page_paging(default_size: int = 20, max_size: int = 100) -> tuple[int, int]:
    page = to_int(request.args.get("page"), 1) or 1
    size = to_int(request.args.get("page_size"), default_size) or default_size
    return max(1, page), max(1, min(max_size, size))


def like(word: str) -> str:
    return "%" + word.replace("[", "[[]").replace("%", "[%]").replace("_", "[_]") + "%"


def flag(value):
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower() if value is not None else ""
    if s in ("true", "1", "yes"):
        return True
    if s in ("false", "0", "no"):
        return False
    return None


class Fields:

    def __init__(self, source: dict):
        self.src = source if isinstance(source, dict) else {}
        self.errors: dict[str, str] = {}

    def fail(self, key: str, message: str):
        self.errors.setdefault(key, message)

    def text(self, key: str, limit: int, required: bool = False, default: str = "") -> str:
        raw = self.src.get(key)
        value = text(raw) if raw is not None else default
        if required and not value:
            self.fail(key, "Required.")
        elif len(value) > limit:
            self.fail(key, f"Use {limit} characters or fewer.")
        return value[:limit]

    def money(self, key: str, required: bool = False):
        raw = self.src.get(key)
        if raw is None or raw == "":
            if required:
                self.fail(key, "Required.")
            return None
        try:
            value = Decimal(str(raw)).quantize(CENTS)
        except (InvalidOperation, ValueError):
            self.fail(key, "Enter an amount.")
            return None
        if value < 0 or value > MAX_MONEY:
            self.fail(key, "Enter an amount of 0 or more.")
            return None
        return value

    def integer(self, key: str, low: int, high: int, default=None, required: bool = False):
        raw = self.src.get(key)
        if raw is None or raw == "":
            if required:
                self.fail(key, "Required.")
            return default
        value = to_int(raw)
        if value is None or isinstance(raw, bool) or value < low or value > high:
            self.fail(key, f"Enter a whole number from {low} to {high}.")
            return default
        return value

    def boolean(self, key: str, default: bool) -> bool:
        if key not in self.src:
            return default
        value = flag(self.src.get(key))
        if value is None:
            self.fail(key, "Use true or false.")
            return default
        return value

    def check(self, message: str = "Check the highlighted fields."):
        if self.errors:
            raise ApiError(400, message, self.errors)
