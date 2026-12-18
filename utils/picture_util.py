from database import db


def picture_id(url: str, width: int, height: int) -> int:
    return db.scalar(
        "MERGE dbo.Pictures WITH (HOLDLOCK) AS t USING (SELECT ? AS url) AS s ON t.url = s.url "
        "WHEN MATCHED THEN UPDATE SET width = ?, height = ? "
        "WHEN NOT MATCHED THEN INSERT (url, width, height) VALUES (?, ?, ?) "
        "OUTPUT INSERTED.id;",
        url, width, height, url, width, height)


def forget_unused() -> None:
    db.execute(
        "DELETE x FROM dbo.Pictures x "
        "WHERE NOT EXISTS (SELECT 1 FROM dbo.ProductImages i WHERE i.picture_id = x.id) "
        "  AND NOT EXISTS (SELECT 1 FROM dbo.ColourImages i WHERE i.picture_id = x.id) "
        "  AND NOT EXISTS (SELECT 1 FROM dbo.Collections c WHERE c.hero_picture_id = x.id)")
