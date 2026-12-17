"""Cutting a text: the ``|||CUT|||`` marker (republic_ner_matching's labellers) and finding a cut text.

A human marks where the next unit starts by putting ``|||CUT|||`` in the text; offsets are those of
the text without markers. A cut may also be given as the text the next unit starts with; ``find``
locates it comparing letters and digits only (HTR noise, line breaks and hyphens do not count).
"""
from __future__ import annotations

import re
import unicodedata

MARKER = "|||CUT|||"
AFTER_MARKER = re.compile(r"\|\|\|\s*CUT\s*\|\|\|\s*([^|]+)", re.I)


def split_marked(text: str) -> tuple[str, list[int]]:
    """Text with markers → (text without markers, cut offsets in it)."""
    parts = text.split(MARKER)
    offs, pos = [], 0
    for p in parts[:-1]:
        pos += len(p)
        offs.append(pos)
    return "".join(parts), offs


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return re.sub(r"[^0-9a-z]", "", "".join(c for c in s if not unicodedata.combining(c)))


def find(text: str, probe: str, n: int = 40) -> int | None:
    """Offset in ``text`` where ``probe`` begins, compared on letters and digits only (its first ``n``)."""
    keep = [k for k, c in enumerate(text) if norm(c)]
    t = "".join(norm(text[k]) for k in keep)
    pos = t.find(norm(probe)[:n])
    return keep[pos] if pos >= 0 else None


def cuts(text: str, probes: list[str], n: int = 40) -> list[int]:
    """Offsets (sorted, > 0) where the probes begin; probes not found are left out."""
    return sorted({o for p in probes if (o := find(text, p, n))})
