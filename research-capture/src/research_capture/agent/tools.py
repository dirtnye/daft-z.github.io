from __future__ import annotations
import json
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import httpx

from research_capture.capture.screenshots import (
    get_screenshots_for_window,
    screenshot_to_base64,
)
from research_capture.config import Config

TOOLS = [
    {
        "name": "get_visits",
        "description": "Retrieve browser visits from the local server within the lookback window.",
        "input_schema": {
            "type": "object",
            "properties": {
                "since_minutes": {
                    "type": "integer",
                    "description": "How many minutes back to fetch visits.",
                }
            },
            "required": ["since_minutes"],
        },
    },
    {
        "name": "get_screenshots",
        "description": "Retrieve desktop screenshots from the lookback window as base64 images.",
        "input_schema": {
            "type": "object",
            "properties": {
                "since_minutes": {
                    "type": "integer",
                    "description": "How many minutes back to fetch screenshots.",
                }
            },
            "required": ["since_minutes"],
        },
    },
    {
        "name": "identify_candidates",
        "description": "Identify visits worth turning into wiki notes. Triggers user approval UI.",
        "input_schema": {
            "type": "object",
            "properties": {
                "candidates": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "visit_id": {"type": "integer"},
                            "rationale": {"type": "string"},
                        },
                        "required": ["visit_id", "rationale"],
                    },
                    "description": "List of visit IDs with rationale for why they're worth noting.",
                }
            },
            "required": ["candidates"],
        },
    },
    {
        "name": "get_visit_full_text",
        "description": "Get the full stored text for a visit by ID.",
        "input_schema": {
            "type": "object",
            "properties": {
                "visit_id": {"type": "integer", "description": "Visit ID to retrieve."}
            },
            "required": ["visit_id"],
        },
    },
    {
        "name": "synthesize_note",
        "description": "Queue a synthesized Obsidian note for a visit.",
        "input_schema": {
            "type": "object",
            "properties": {
                "visit_id": {"type": "integer"},
                "title": {"type": "string"},
                "tags": {"type": "array", "items": {"type": "string"}},
                "source_type": {
                    "type": "string",
                    "enum": ["docs", "article", "tutorial", "tool", "repo", "paper", "blog", "other"],
                },
                "summary": {"type": "string"},
                "key_points": {"type": "array", "items": {"type": "string"}},
                "extended_notes": {"type": "string"},
                "related_visit_ids": {"type": "array", "items": {"type": "integer"}},
            },
            "required": ["visit_id", "title", "tags", "source_type", "summary", "key_points"],
        },
    },
    {
        "name": "write_to_vault",
        "description": "Write all queued notes to the Obsidian vault.",
        "input_schema": {
            "type": "object",
            "properties": {
                "merge_mode": {
                    "type": "boolean",
                    "description": "If true, write to vault root (merge mode). If false, write to dated subfolder (standalone mode).",
                }
            },
            "required": [],
        },
    },
]


@dataclass
class NoteData:
    visit_id: int
    title: str
    url: str
    tags: list[str]
    source_type: str
    summary: str
    key_points: list[str]
    extended_notes: str = ""
    related_visit_ids: list[int] = field(default_factory=list)


class ToolDispatcher:
    def __init__(self, config: Config, lookback_minutes: int):
        self.config = config
        self.lookback_minutes = lookback_minutes
        self.candidates: list[dict] = []
        self.approved_ids: list[int] = []
        self.queued_notes: list[NoteData] = []
        self.visits_cache: dict[int, dict] = {}

    def dispatch(self, tool_name: str, tool_input: dict) -> Any:
        dispatch = {
            "get_visits": self._tool_get_visits,
            "get_screenshots": self._tool_get_screenshots,
            "identify_candidates": self._tool_identify_candidates,
            "get_visit_full_text": self._tool_get_visit_full_text,
            "synthesize_note": self._tool_synthesize_note,
            "write_to_vault": self._tool_write_to_vault,
        }
        return dispatch[tool_name](tool_input)

    def _tool_get_visits(self, inp: dict) -> list[dict]:
        minutes = inp.get("since_minutes", self.lookback_minutes)
        url = f"http://127.0.0.1:{self.config.server_port}/visits"
        with httpx.Client(timeout=10) as client:
            resp = client.get(url, params={"since_minutes": minutes})
            resp.raise_for_status()
            visits = resp.json()
        result = []
        for v in visits:
            self.visits_cache[v["id"]] = v
            result.append({
                "id": v["id"],
                "url": v["url"],
                "title": v["title"],
                "excerpt": v["text"][:2000],
                "visited_at": v["visited_at"],
            })
        return result

    def _tool_get_screenshots(self, inp: dict) -> list[dict]:
        minutes = inp.get("since_minutes", self.lookback_minutes)
        until_dt = datetime.now(timezone.utc)
        since_dt = until_dt - timedelta(minutes=minutes)
        output_dir = Path(self.config.screenshot_dir)
        if not output_dir.exists():
            return []
        paths = get_screenshots_for_window(output_dir, since_dt, until_dt)
        return [
            {
                "path": str(p),
                "timestamp": p.stem,
                "base64": screenshot_to_base64(p),
                "media_type": "image/png",
            }
            for p in paths
        ]

    def _tool_identify_candidates(self, inp: dict) -> str:
        self.candidates = inp.get("candidates", [])
        return "__APPROVAL_GATE__"

    def _tool_get_visit_full_text(self, inp: dict) -> dict:
        visit_id = inp["visit_id"]
        if visit_id in self.visits_cache:
            v = self.visits_cache[visit_id]
            return {"visit_id": visit_id, "url": v["url"], "title": v["title"], "text": v["text"]}
        url = f"http://127.0.0.1:{self.config.server_port}/visits"
        with httpx.Client(timeout=10) as client:
            resp = client.get(url)
            resp.raise_for_status()
            for v in resp.json():
                self.visits_cache[v["id"]] = v
                if v["id"] == visit_id:
                    return {"visit_id": visit_id, "url": v["url"], "title": v["title"], "text": v["text"]}
        return {"visit_id": visit_id, "error": "not found"}

    def _tool_synthesize_note(self, inp: dict) -> dict:
        visit_id = inp["visit_id"]
        url = ""
        if visit_id in self.visits_cache:
            url = self.visits_cache[visit_id].get("url", "")
        note = NoteData(
            visit_id=visit_id,
            title=inp["title"],
            url=url,
            tags=inp.get("tags", []),
            source_type=inp.get("source_type", "other"),
            summary=inp["summary"],
            key_points=inp.get("key_points", []),
            extended_notes=inp.get("extended_notes", ""),
            related_visit_ids=inp.get("related_visit_ids", []),
        )
        self.queued_notes.append(note)
        return {"status": "queued", "title": note.title}

    def _tool_write_to_vault(self, inp: dict) -> dict:
        merge_mode = inp.get("merge_mode", False)
        if not self.queued_notes:
            return {"status": "ok", "notes_written": 0}
        from research_capture.obsidian.writer import write_session
        paths = write_session(
            notes=self.queued_notes,
            merge_mode=merge_mode,
            config=self.config,
        )
        return {"status": "ok", "notes_written": len(paths), "paths": [str(p) for p in paths]}
