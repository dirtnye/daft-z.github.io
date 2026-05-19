from __future__ import annotations
from urllib.parse import urlparse

import questionary


def run_approval(candidates: list[dict]) -> list[int]:
    if not candidates:
        return []

    choices = []
    for c in candidates:
        vid = c["visit_id"]
        # Try to get title/url from candidate or just use id
        title = c.get("title", f"Visit {vid}")
        url = c.get("url", "")
        domain = urlparse(url).netloc if url else ""
        rationale = c.get("rationale", "")
        label = f"[{vid}] {title}"
        if domain:
            label += f"  ({domain})"
        if rationale:
            label += f"\n       {rationale}"
        choices.append(
            questionary.Choice(title=label, value=vid, checked=True)
        )

    selected = questionary.checkbox(
        "Select pages to turn into wiki notes (space to toggle, enter to confirm):",
        choices=choices,
    ).ask()

    return selected or []
