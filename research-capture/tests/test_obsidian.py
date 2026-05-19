import pytest
from pathlib import Path

from research_capture.obsidian.templates import slugify, render_note
from research_capture.obsidian.linker import build_links
from research_capture.obsidian.writer import write_session, _unique_filename
from research_capture.agent.tools import NoteData
from research_capture.config import Config


def test_slugify_basic():
    assert slugify("Hello World!") == "hello-world"


def test_slugify_special_chars():
    assert slugify("TouchDesigner — Generative Art") == "touchdesigner-generative-art"


def test_slugify_empty():
    assert slugify("!!!") == "untitled"


def test_render_note_has_sections():
    content = render_note(
        title="Test Note",
        url="https://example.com",
        date="2025-05-19",
        tags=["test", "example"],
        source_type="article",
        session="2025-05-19T10:00",
        summary="A test summary.",
        key_points=["Point one", "Point two"],
        related=["Other Note"],
    )
    assert "## Summary" in content
    assert "## Key Points" in content
    assert "## Related" in content
    assert "[[Other Note]]" in content
    assert "title: \"Test Note\"" in content


def make_note(visit_id: int, title: str, tags: list, url: str = "") -> NoteData:
    return NoteData(
        visit_id=visit_id,
        title=title,
        url=url or f"https://example{visit_id}.com",
        tags=tags,
        source_type="article",
        summary="summary " * 10,
        key_points=["point"],
    )


def test_build_links_shared_tags():
    notes = [
        make_note(1, "Note A", ["python", "tool"]),
        make_note(2, "Note B", ["python", "cli"]),
        make_note(3, "Note C", ["rust", "systems"]),
    ]
    links = build_links(notes)
    # Notes 1 and 2 share "python" tag → score ≥ 2
    assert 2 in links[1]
    assert 1 in links[2]
    # Note 3 shares nothing with 1 or 2
    assert 3 not in links[1]


def test_build_links_same_domain():
    notes = [
        make_note(1, "Page A", [], url="https://docs.python.org/a"),
        make_note(2, "Page B", [], url="https://docs.python.org/b"),
    ]
    links = build_links(notes)
    # Same domain = score 1; need score >= 2, so no link unless also term overlap
    # Both have empty tags and same domain → score 1, below threshold
    assert 2 not in links.get(1, [])


def test_unique_filename(tmp_path):
    (tmp_path / "my-note.md").write_text("existing")
    p = _unique_filename(tmp_path, "my-note")
    assert p.name == "my-note (2).md"
    (tmp_path / "my-note (2).md").write_text("existing")
    p = _unique_filename(tmp_path, "my-note")
    assert p.name == "my-note (3).md"


def test_write_session_creates_files(tmp_path):
    cfg = Config()
    cfg.vault_path = str(tmp_path / "vault")
    notes = [
        make_note(1, "Python Docs", ["python", "docs"]),
        make_note(2, "FastAPI Guide", ["python", "fastapi", "web"]),
    ]
    paths = write_session(notes, merge_mode=False, config=cfg, session_id="2025-05-19T10:00")
    md_files = [p for p in paths if p.name != "_MOC.md"]
    moc = [p for p in paths if p.name == "_MOC.md"]
    assert len(md_files) == 2
    assert len(moc) == 1
    moc_text = moc[0].read_text()
    assert "Research Session" in moc_text
    assert "graph LR" in moc_text
