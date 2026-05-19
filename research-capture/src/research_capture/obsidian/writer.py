from __future__ import annotations
from datetime import datetime
from pathlib import Path

from research_capture.config import Config
from research_capture.obsidian.linker import build_links, build_mermaid_edges
from research_capture.obsidian.templates import render_note, render_moc, slugify


def _unique_filename(directory: Path, base_slug: str) -> Path:
    candidate = directory / f"{base_slug}.md"
    if not candidate.exists():
        return candidate
    n = 2
    while True:
        candidate = directory / f"{base_slug} ({n}).md"
        if not candidate.exists():
            return candidate
        n += 1


def write_session(
    notes: list,
    merge_mode: bool,
    config: Config,
    session_id: str | None = None,
) -> list[Path]:
    if not notes:
        return []

    session_id = session_id or datetime.now().strftime("%Y-%m-%dT%H:%M")
    date_str = session_id[:10]
    vault = Path(config.vault_path)

    if merge_mode:
        output_dir = vault
    else:
        output_dir = vault / "Research Captures" / date_str

    output_dir.mkdir(parents=True, exist_ok=True)

    links = build_links(notes)

    # Build slug map for resolving related IDs to titles
    slug_map = {n.visit_id: slugify(n.title) for n in notes}
    title_map = {n.visit_id: n.title for n in notes}

    written: list[Path] = []
    note_meta: list[dict] = []

    for note in notes:
        related_titles = [title_map[rid] for rid in links.get(note.visit_id, []) if rid in title_map]
        # Also add explicitly provided related visit ids from agent
        for rid in note.related_visit_ids:
            if rid in title_map and title_map[rid] not in related_titles:
                related_titles.append(title_map[rid])

        content = render_note(
            title=note.title,
            url=note.url,
            date=date_str,
            tags=note.tags,
            source_type=note.source_type,
            session=session_id,
            summary=note.summary,
            key_points=note.key_points,
            extended_notes=note.extended_notes,
            related=related_titles,
        )
        slug = slug_map[note.visit_id]
        path = _unique_filename(output_dir, slug)
        path.write_text(content, encoding="utf-8")
        written.append(path)
        note_meta.append({
            "slug": slug,
            "title": note.title,
            "tags": note.tags,
            "source_type": note.source_type,
        })

    # Write MOC
    mermaid_edges = build_mermaid_edges(notes, links)
    moc_content = render_moc(
        session_id=session_id,
        date=date_str,
        notes=note_meta,
        mermaid_edges=mermaid_edges,
    )
    moc_path = output_dir / "_MOC.md"
    moc_path.write_text(moc_content, encoding="utf-8")
    written.append(moc_path)

    if merge_mode:
        _append_to_root_moc(vault, session_id, date_str, note_meta)

    return written


def _append_to_root_moc(vault: Path, session_id: str, date_str: str, note_meta: list[dict]) -> None:
    for name in ("MOC.md", "index.md"):
        root_moc = vault / name
        if root_moc.exists():
            existing = root_moc.read_text(encoding="utf-8")
            links = "\n".join(f"  - [[{n['slug']}|{n['title']}]]" for n in note_meta)
            section = f"\n### Research Capture — {date_str} (session {session_id})\n{links}\n"
            root_moc.write_text(existing + section, encoding="utf-8")
            return
