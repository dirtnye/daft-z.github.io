from __future__ import annotations
import re
from datetime import datetime


def slugify(title: str) -> str:
    slug = title.lower()
    slug = re.sub(r"[^\w\s-]", "", slug)
    slug = re.sub(r"[\s_]+", "-", slug)
    slug = re.sub(r"-+", "-", slug).strip("-")
    return slug or "untitled"


def render_note(
    title: str,
    url: str,
    date: str,
    tags: list[str],
    source_type: str,
    session: str,
    summary: str,
    key_points: list[str],
    extended_notes: str = "",
    related: list[str] | None = None,
) -> str:
    tag_yaml = "[" + ", ".join(tags) + "]"
    related_links = "\n".join(f"- [[{r}]]" for r in (related or []))
    kp_lines = "\n".join(f"- {kp}" for kp in key_points)

    domain = ""
    try:
        from urllib.parse import urlparse
        domain = urlparse(url).netloc
    except Exception:
        pass

    parts = [
        "---",
        f'title: "{title}"',
        f'url: "{url}"',
        f"date: {date}",
        f"tags: {tag_yaml}",
        f"source_type: {source_type}",
        f"session: {session}",
        "---",
        "",
        f"# {title}",
        "",
        f"> **Source**: [{domain}]({url})",
        f"> **Captured**: {date}",
        "",
        "## Summary",
        summary,
        "",
        "## Key Points",
        kp_lines,
        "",
    ]
    if extended_notes:
        parts += ["## Notes", extended_notes, ""]
    if related:
        parts += ["## Related", related_links, ""]

    return "\n".join(parts)


def render_moc(
    session_id: str,
    date: str,
    notes: list[dict],
    mermaid_edges: list[tuple[str, str]],
) -> str:
    note_list = "\n".join(
        f"- [[{n['slug']}|{n['title']}]] — {n['source_type']}" for n in notes
    )
    tag_counts: dict[str, int] = {}
    for n in notes:
        for t in n.get("tags", []):
            tag_counts[t] = tag_counts.get(t, 0) + 1
    tag_cloud = " ".join(
        f"#{t}" for t, _ in sorted(tag_counts.items(), key=lambda x: -x[1])
    )

    mermaid_lines = ["graph LR"]
    for src, dst in mermaid_edges:
        mermaid_lines.append(f'    {src} --- {dst}')
    mermaid_block = "```mermaid\n" + "\n".join(mermaid_lines) + "\n```"

    parts = [
        "---",
        f"title: Research Session MOC — {date}",
        f"date: {date}",
        f"session: {session_id}",
        "tags: [moc, research-capture]",
        "---",
        "",
        f"# Research Session — {date}",
        "",
        "## Notes",
        note_list,
        "",
        "## Connections",
        mermaid_block,
        "",
        "## Tags",
        tag_cloud,
        "",
    ]
    return "\n".join(parts)
