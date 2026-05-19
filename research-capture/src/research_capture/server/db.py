from __future__ import annotations
import aiosqlite
from pathlib import Path


async def init_db(db_path: str) -> None:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    async with aiosqlite.connect(db_path) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS visits (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                url         TEXT NOT NULL,
                title       TEXT NOT NULL DEFAULT '',
                text        TEXT NOT NULL DEFAULT '',
                visited_at  TEXT NOT NULL,
                ingested    INTEGER NOT NULL DEFAULT 0
            )
        """)
        # Deduplicate: same URL within same minute
        await db.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS uq_visits_url_minute
            ON visits (url, strftime('%Y-%m-%dT%H:%M', visited_at))
        """)
        await db.commit()


async def get_db(db_path: str):
    db = await aiosqlite.connect(db_path)
    db.row_factory = aiosqlite.Row
    try:
        yield db
    finally:
        await db.close()
