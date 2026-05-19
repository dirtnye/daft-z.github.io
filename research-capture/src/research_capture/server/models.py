from __future__ import annotations
from datetime import datetime
from pydantic import BaseModel


class VisitIn(BaseModel):
    url: str
    title: str = ""
    text: str = ""
    visited_at: datetime | None = None


class VisitOut(BaseModel):
    id: int
    url: str
    title: str
    text: str
    visited_at: datetime
    ingested: bool
