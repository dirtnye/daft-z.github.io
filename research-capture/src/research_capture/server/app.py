from __future__ import annotations
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Optional

import aiosqlite
from fastapi import FastAPI, Depends, Query
from fastapi.middleware.cors import CORSMiddleware

from research_capture.config import load_config
from research_capture.server.db import init_db, get_db
from research_capture.server.models import VisitIn, VisitOut

_cfg = load_config()
_db_path = _cfg.db_path


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db(_db_path)
    # Start screenshot daemon if on macOS
    try:
        import platform
        if platform.system() == "Darwin":
            from research_capture.capture.screenshots import ScreenshotDaemon
            from pathlib import Path
            daemon = ScreenshotDaemon(
                interval_seconds=_cfg.screenshot_interval_seconds,
                output_dir=Path(_cfg.screenshot_dir),
            )
            daemon.start()
    except Exception:
        pass
    yield


app = FastAPI(title="research-capture", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1", "http://localhost"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def _db_dep():
    return get_db(_db_path)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/visits", response_model=VisitOut, status_code=201)
async def create_visit(body: VisitIn, db=Depends(_db_dep)):
    async with db as conn:
        visited_at = body.visited_at or datetime.now(timezone.utc)
        visited_at_str = visited_at.isoformat()
        text = body.text[: _cfg.max_text_chars]
        try:
            cur = await conn.execute(
                """
                INSERT OR IGNORE INTO visits (url, title, text, visited_at)
                VALUES (?, ?, ?, ?)
                """,
                (body.url, body.title, text, visited_at_str),
            )
            await conn.commit()
            row_id = cur.lastrowid
            if row_id:
                row = await (await conn.execute(
                    "SELECT * FROM visits WHERE id = ?", (row_id,)
                )).fetchone()
            else:
                row = await (await conn.execute(
                    """
                    SELECT * FROM visits
                    WHERE url = ? AND strftime('%Y-%m-%dT%H:%M', visited_at) = strftime('%Y-%m-%dT%H:%M', ?)
                    """,
                    (body.url, visited_at_str),
                )).fetchone()
        except aiosqlite.IntegrityError:
            row = await (await conn.execute(
                "SELECT * FROM visits WHERE url = ? ORDER BY id DESC LIMIT 1",
                (body.url,),
            )).fetchone()
        return VisitOut(
            id=row["id"],
            url=row["url"],
            title=row["title"],
            text=row["text"],
            visited_at=datetime.fromisoformat(row["visited_at"]),
            ingested=bool(row["ingested"]),
        )


@app.get("/visits", response_model=list[VisitOut])
async def list_visits(
    since_minutes: Optional[int] = Query(None),
    since: Optional[str] = Query(None),
    until: Optional[str] = Query(None),
    db=Depends(_db_dep),
):
    async with db as conn:
        clauses = []
        params: list = []
        if since_minutes is not None:
            clauses.append(
                "datetime(visited_at) >= datetime('now', ? || ' minutes')"
            )
            params.append(f"-{since_minutes}")
        if since:
            clauses.append("visited_at >= ?")
            params.append(since)
        if until:
            clauses.append("visited_at <= ?")
            params.append(until)
        where = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = await (
            await conn.execute(
                f"SELECT * FROM visits {where} ORDER BY visited_at DESC",
                params,
            )
        ).fetchall()
        return [
            VisitOut(
                id=r["id"],
                url=r["url"],
                title=r["title"],
                text=r["text"],
                visited_at=datetime.fromisoformat(r["visited_at"]),
                ingested=bool(r["ingested"]),
            )
            for r in rows
        ]
