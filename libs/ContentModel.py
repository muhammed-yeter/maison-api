from flask import current_app

from libs.ResponseLib import ApiError
from utils.validation_util import text
from utils.admin_util import Fields
from libs.site.SiteContentModel import (PAGE_KEYS, PLACEMENTS, TABLE_KEYS, SiteContentModel, banner_dto, load_grids,
                                        load_sections, page_dto, table_dto)

PAGE_NAMES = {"about": "Our story", "delivery-returns": "Delivery & returns", "faq": "FAQ", "privacy": "Privacy policy",
              "terms": "Terms of sale", "size-guide": "Size guide"}


def _str_list(f: Fields, key: str, raw, most: int, limit: int, required: bool = False) -> list[str]:
    if raw is None:
        raw = []
    if not isinstance(raw, list):
        f.fail(key, "Send a list.")
        return []
    if len(raw) > most:
        f.fail(key, f"Use {most} or fewer.")
    out = []
    for n, item in enumerate(raw[:most]):
        value = text(item)
        if len(value) > limit:
            f.fail(f"{key}[{n}]", f"Use {limit} characters or fewer.")
        if value:
            out.append(value[:limit])
        elif required:
            f.fail(f"{key}[{n}]", "Required.")
    return out


class ContentModel:
    def __init__(self):
        self.db = current_app.db

    def get_pages(self) -> list[dict]:
        found = {p["page_key"]: p for p in SiteContentModel().get_pages()}
        return [{**found[s], "name": PAGE_NAMES[s]} if s in found else
                {"page_key": s, "name": PAGE_NAMES[s], "eyebrow": "", "title": "", "intro": "", "accordion": s == "faq",
                 "updated": "", "sections": [], "updated_at": None}
                for s in PAGE_KEYS]

    def update_page(self, page_key: str, b: dict) -> dict:
        if page_key not in PAGE_KEYS:
            raise ApiError(404, "That page doesn't exist.")
        f = Fields(b)
        d = {"eyebrow": f.text("eyebrow", 80), "title": f.text("title", 160, required=True), "intro": f.text("intro", 600),
             "accordion": f.boolean("accordion", page_key == "faq"), "updated": f.text("updated", 40)}
        raw = b.get("sections")
        if not isinstance(raw, list):
            f.fail("sections", "Send a list of sections.")
            raw = []
        if len(raw) > 30:
            f.fail("sections", "Use 30 sections or fewer.")
        sections = []
        for n, s in enumerate(raw[:30]):
            s = s if isinstance(s, dict) else {}
            heading = text(s.get("heading"))
            if not heading:
                f.fail(f"sections[{n}].heading", "Give this section a heading.")
            elif len(heading) > 160:
                f.fail(f"sections[{n}].heading", "Use 160 characters or fewer.")
            body = _str_list(f, f"sections[{n}].body", s.get("body"), 20, 2000)
            points = _str_list(f, f"sections[{n}].list", s.get("list"), 30, 500)
            if not body and not points:
                f.fail(f"sections[{n}].body", "Add some text or a list.")
            if d["accordion"] and not body:
                f.fail(f"sections[{n}].body", "An FAQ answer needs some text.")
            section = {"heading": heading[:160]}
            if body:
                section["body"] = body
            if points:
                section["list"] = points
            sections.append(section)
        f.check()
        with self.db.transaction():
            self.db.execute(
                "MERGE dbo.InfoPages WITH (HOLDLOCK) AS t USING (SELECT ? AS page_key) AS s ON t.page_key = s.page_key "
                "WHEN MATCHED THEN UPDATE SET eyebrow = ?, title = ?, intro = ?, is_accordion = ?, updated_label = ?, "
                "  updated_at = SYSUTCDATETIME() "
                "WHEN NOT MATCHED THEN INSERT (page_key, eyebrow, title, intro, is_accordion, updated_label) "
                "  VALUES (?, ?, ?, ?, ?, ?);",
                page_key, d["eyebrow"], d["title"], d["intro"], 1 if d["accordion"] else 0, d["updated"],
                page_key, d["eyebrow"], d["title"], d["intro"], 1 if d["accordion"] else 0, d["updated"])
            self.db.execute("DELETE FROM dbo.InfoPageSections WHERE page_key = ?", page_key)
            for n, s in enumerate(sections):
                self.db.execute("INSERT INTO dbo.InfoPageSections (page_key, section_order, heading) VALUES (?, ?, ?)",
                           page_key, n, s["heading"])
                for kind, key in (("paragraph", "body"), ("point", "list")):
                    for k, line in enumerate(s.get(key, [])):
                        self.db.execute("INSERT INTO dbo.InfoPageLines (page_key, section_order, kind, line_order, text) "
                                   "VALUES (?, ?, ?, ?, ?)", page_key, n, kind, k, line)
        row = self.db.one("SELECT * FROM dbo.InfoPages WHERE page_key = ?", page_key)
        return {**page_dto(row, load_sections(page_key).get(page_key, [])), "name": PAGE_NAMES[page_key]}

    def get_size_tables(self) -> list[dict]:
        return SiteContentModel().get_size_tables()

    def update_size_table(self, key: str, b: dict) -> dict:
        if key not in TABLE_KEYS:
            raise ApiError(404, "That size table doesn't exist.")
        f = Fields(b)
        title = f.text("title", 60, required=True)
        caption = f.text("caption", 120)
        headers = _str_list(f, "headers", b.get("headers"), 10, 40, required=True)
        if not headers:
            f.fail("headers", "Add at least one column.")
        raw_rows = b.get("rows") if isinstance(b.get("rows"), list) else None
        if raw_rows is None:
            f.fail("rows", "Send a list of rows.")
            raw_rows = []
        if len(raw_rows) > 30:
            f.fail("rows", "Use 30 rows or fewer.")
        rows = []
        for n, r in enumerate(raw_rows[:30]):
            if not isinstance(r, list):
                f.fail(f"rows[{n}]", "Send each row as a list of cells.")
                continue
            cells = [text(c)[:40] for c in r]
            if any(len(text(c)) > 40 for c in r):
                f.fail(f"rows[{n}]", "Keep each cell to 40 characters or fewer.")
            if len(cells) != len(headers):
                f.fail(f"rows[{n}]", f"Each row needs {len(headers)} cells, one for each column.")
            if not any(cells):
                f.fail(f"rows[{n}]", "This row is empty.")
            rows.append(cells)
        f.check()
        with self.db.transaction():
            self.db.execute(
                "MERGE dbo.SizeGuideTables WITH (HOLDLOCK) AS t USING (SELECT ? AS table_key) AS s ON t.table_key = s.table_key "
                "WHEN MATCHED THEN UPDATE SET title = ?, caption = ?, updated_at = SYSUTCDATETIME() "
                "WHEN NOT MATCHED THEN INSERT (table_key, title, caption, sort_order) VALUES (?, ?, ?, ?);",
                key, title, caption, key, title, caption, TABLE_KEYS.index(key))
            self.db.execute("DELETE FROM dbo.SizeGuideColumns WHERE table_key = ?", key)
            for c, header in enumerate(headers):
                self.db.execute("INSERT INTO dbo.SizeGuideColumns (table_key, column_order, header) VALUES (?, ?, ?)", key, c, header)
            for r, cells in enumerate(rows):
                for c, value in enumerate(cells):
                    self.db.execute("INSERT INTO dbo.SizeGuideCells (table_key, row_order, column_order, value) VALUES (?, ?, ?, ?)",
                               key, r, c, value)
        return table_dto(self.db.one("SELECT * FROM dbo.SizeGuideTables WHERE table_key = ?", key), load_grids(key).get(key))

    def get_banners(self) -> dict:
        return SiteContentModel().get_banners()

    def update_banner(self, placement: str, b: dict) -> dict:
        if placement not in PLACEMENTS:
            raise ApiError(404, "That banner doesn't exist.")
        f = Fields(b)
        is_active = True if placement == "hero" else f.boolean("is_active", True)
        collection_id = f.integer("collection_id", 1, 2_000_000_000, required=True)
        f.check()
        if not self.db.scalar("SELECT 1 FROM dbo.Collections WHERE id = ?", collection_id):
            raise ApiError(400, "Pick a collection.", {"collection_id": "That collection doesn't exist."})
        with self.db.transaction():
            self.db.execute(
                "MERGE dbo.HomeBanners WITH (HOLDLOCK) AS t USING (SELECT ? AS placement) AS s ON t.placement = s.placement "
                "WHEN MATCHED THEN UPDATE SET is_active = ?, collection_id = ?, updated_at = SYSUTCDATETIME() "
                "WHEN NOT MATCHED THEN INSERT (placement, is_active, collection_id) VALUES (?, ?, ?);",
                placement, 1 if is_active else 0, collection_id, placement, 1 if is_active else 0, collection_id)
        return banner_dto(self.db.one("SELECT * FROM dbo.HomeBanners WHERE placement = ?", placement))
