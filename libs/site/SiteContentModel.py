from flask import current_app
from collections import defaultdict

from database import db

PAGE_KEYS = ("about", "delivery-returns", "faq", "privacy", "terms", "size-guide")
TABLE_KEYS = ("women", "men", "denim")
PLACEMENTS = ("hero", "feature")


def load_sections(page_key: str | None = None) -> dict[str, list]:
    where, params = ("WHERE page_key = ? ", [page_key]) if page_key else ("", [])
    pages: dict[str, dict[int, dict]] = defaultdict(dict)
    for r in db.all(f"SELECT page_key, section_order, heading FROM dbo.InfoPageSections {where}ORDER BY page_key, section_order", *params):
        pages[r["page_key"]][r["section_order"]] = {"heading": r["heading"]}
    for r in db.all(f"SELECT page_key, section_order, kind, text FROM dbo.InfoPageLines {where}"
                    f"ORDER BY page_key, section_order, kind, line_order", *params):
        key = "body" if r["kind"] == "paragraph" else "list"
        pages[r["page_key"]][r["section_order"]].setdefault(key, []).append(r["text"])
    return {s: list(sections.values()) for s, sections in pages.items()}


def load_grids(key: str | None = None) -> dict[str, dict]:
    where, params = ("WHERE table_key = ? ", [key]) if key else ("", [])
    grids: dict[str, dict] = defaultdict(lambda: {"headers": [], "rows": {}})
    for r in db.all(f"SELECT table_key, header FROM dbo.SizeGuideColumns {where}ORDER BY table_key, column_order", *params):
        grids[r["table_key"]]["headers"].append(r["header"])
    for r in db.all(f"SELECT table_key, row_order, column_order, value FROM dbo.SizeGuideCells {where}"
                    f"ORDER BY table_key, row_order, column_order", *params):
        g = grids[r["table_key"]]
        row = g["rows"].setdefault(r["row_order"], [""] * len(g["headers"]))
        if 0 <= r["column_order"] < len(row):
            row[r["column_order"]] = r["value"]
    return {k: {"headers": g["headers"], "rows": list(g["rows"].values())} for k, g in grids.items()}


def page_dto(r: dict, sections: list) -> dict:
    return {
        "page_key": r["page_key"], "eyebrow": r["eyebrow"], "title": r["title"], "intro": r["intro"],
        "accordion": bool(r["is_accordion"]), "updated": r["updated_label"],
        "sections": sections, "updated_at": r["updated_at"],
    }


def table_dto(r: dict, grid: dict | None) -> dict:
    grid = grid or {"headers": [], "rows": []}
    return {"key": r["table_key"], "title": r["title"], "caption": r["caption"],
            "headers": grid["headers"], "rows": grid["rows"], "updated_at": r["updated_at"]}


def banner_dto(r: dict) -> dict:
    return {"placement": r["placement"], "is_active": bool(r["is_active"]), "collection_id": r["collection_id"],
            "updated_at": r["updated_at"]}


class SiteContentModel:
    def __init__(self):
        self.db = current_app.db

    def get_pages(self) -> list[dict]:
        sections = load_sections()
        return [page_dto(r, sections.get(r["page_key"], [])) for r in self.db.all("SELECT * FROM dbo.InfoPages ORDER BY page_key")]

    def get_size_tables(self) -> list[dict]:
        grids = load_grids()
        return [table_dto(r, grids.get(r["table_key"]))
                for r in self.db.all("SELECT * FROM dbo.SizeGuideTables ORDER BY sort_order, table_key")]

    def get_banners(self) -> dict:
        found = {r["placement"]: banner_dto(r) for r in self.db.all("SELECT * FROM dbo.HomeBanners")}
        return {p: found.get(p) for p in PLACEMENTS}

    def get_content(self) -> dict:
        pages = {}
        for p in self.get_pages():
            p.pop("updated_at")
            pages[p.pop("page_key")] = p
        tables = []
        for t in self.get_size_tables():
            t.pop("updated_at")
            tables.append(t)
        home = {}
        for key, b in self.get_banners().items():
            if b:
                b.pop("updated_at")
                b.pop("placement")
                home[key] = b
        return {"pages": pages, "size_guide": tables, "home": home}
