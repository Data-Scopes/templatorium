"""templatorium: evidence-based pairing and recognising of formulaic historical text.

A span or a candidate is scored by channels that each say what they matched: anchors (fixed wording
with variants, found HTR-robustly by fuzzy-search), slots (the variable parts next to an anchor,
checked against seed lists and what recurs), dates (via a plugin), and, for pairing, a word table
learned from aligned pairs. What differs per corpus or period lives in a TOML profile.
"""
from .engine import Engine, Span

__all__ = ["Engine", "Span"]
__version__ = "0.1.0"
