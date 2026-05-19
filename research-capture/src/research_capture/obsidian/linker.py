from __future__ import annotations
import math
import re
from collections import Counter
from urllib.parse import urlparse

STOPWORDS = {
    "the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for",
    "of", "with", "by", "from", "is", "are", "was", "were", "be", "been",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "that", "this", "these", "those", "it", "its",
    "as", "not", "no", "so", "if", "we", "you", "he", "she", "they", "i",
    "my", "your", "our", "their", "how", "what", "when", "where", "which",
    "who", "can", "use", "used", "also", "more", "than", "about", "into",
    "up", "out", "just", "all", "any", "each", "only", "other", "then",
}


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-z]{3,}", text.lower())
    return [w for w in words if w not in STOPWORDS]


def _tfidf_top(text: str, n: int = 20) -> set[str]:
    toks = _tokens(text)
    if not toks:
        return set()
    counts = Counter(toks)
    total = len(toks)
    scored = sorted(counts.items(), key=lambda x: x[1] / total, reverse=True)
    return {w for w, _ in scored[:n]}


def build_links(notes: list) -> dict[int, list[int]]:
    """Return adjacency map: visit_id → list of related visit_ids."""
    links: dict[int, list[int]] = {n.visit_id: [] for n in notes}
    note_terms = {n.visit_id: _tfidf_top(n.summary + " " + n.extended_notes) for n in notes}
    note_tags = {n.visit_id: set(t.lower() for t in n.tags) for n in notes}
    note_domains = {}
    for n in notes:
        try:
            note_domains[n.visit_id] = urlparse(n.url).netloc
        except Exception:
            note_domains[n.visit_id] = ""

    for i, a in enumerate(notes):
        for b in notes[i + 1:]:
            score = 0
            shared_tags = note_tags[a.visit_id] & note_tags[b.visit_id]
            score += len(shared_tags) * 2
            if note_domains[a.visit_id] and note_domains[a.visit_id] == note_domains[b.visit_id]:
                score += 1
            shared_terms = note_terms[a.visit_id] & note_terms[b.visit_id]
            score += min(len(shared_terms), 3)
            if score >= 2:
                links[a.visit_id].append(b.visit_id)
                links[b.visit_id].append(a.visit_id)
    return links


def build_mermaid_edges(
    notes: list, links: dict[int, list[int]]
) -> list[tuple[str, str]]:
    from research_capture.obsidian.templates import slugify
    slug_map = {n.visit_id: slugify(n.title) for n in notes}
    seen: set[frozenset] = set()
    edges = []
    for vid, related in links.items():
        for rid in related:
            key = frozenset([vid, rid])
            if key not in seen:
                seen.add(key)
                edges.append((slug_map[vid], slug_map[rid]))
    return edges
