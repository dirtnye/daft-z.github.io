import pytest
from research_capture.agent.tools import TOOLS, ToolDispatcher
from research_capture.config import Config


def make_config(tmp_path) -> Config:
    cfg = Config()
    cfg.vault_path = str(tmp_path / "vault")
    cfg.screenshot_dir = str(tmp_path / "screenshots")
    return cfg


def test_tool_schemas():
    names = {t["name"] for t in TOOLS}
    assert names == {
        "get_visits",
        "get_screenshots",
        "identify_candidates",
        "get_visit_full_text",
        "synthesize_note",
        "write_to_vault",
    }
    for tool in TOOLS:
        assert "name" in tool
        assert "description" in tool
        assert "input_schema" in tool


def test_identify_candidates_sets_state(tmp_path):
    cfg = make_config(tmp_path)
    dispatcher = ToolDispatcher(config=cfg, lookback_minutes=30)
    candidates = [{"visit_id": 1, "rationale": "good article"}]
    result = dispatcher.dispatch("identify_candidates", {"candidates": candidates})
    assert result == "__APPROVAL_GATE__"
    assert dispatcher.candidates == candidates


def test_synthesize_note_queues(tmp_path):
    cfg = make_config(tmp_path)
    dispatcher = ToolDispatcher(config=cfg, lookback_minutes=30)
    dispatcher.visits_cache[42] = {"url": "https://example.com", "title": "Ex", "text": "..."}
    inp = {
        "visit_id": 42,
        "title": "Example Note",
        "tags": ["python", "tool"],
        "source_type": "docs",
        "summary": "A summary",
        "key_points": ["point one", "point two"],
    }
    result = dispatcher.dispatch("synthesize_note", inp)
    assert result["status"] == "queued"
    assert len(dispatcher.queued_notes) == 1
    assert dispatcher.queued_notes[0].title == "Example Note"
