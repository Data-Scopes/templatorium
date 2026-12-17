"""Period spelling folding, as named rule sets."""
from __future__ import annotations

import re

RULES: dict[str, list[tuple[str, str]]] = {
    # 17th-century Dutch HTR: ij/y, ck/k, c/k, ae/a, uy/ui, gh/g, th/t, dt/t
    "dutch_17c": [("ij", "y"), ("ck", "k"), ("c", "k"), ("ae", "a"), ("uy", "ui"), ("gh", "g"), ("th", "t"), ("dt", "t")],
    "none": [],
}


def fold(word: str, rules: str = "dutch_17c") -> str:
    w = word.lower()
    for a, b in RULES[rules]:
        w = w.replace(a, b)
    return re.sub(r"[^a-z]", "", w)


def stem(word: str, rules: str = "dutch_17c", length: int = 6) -> str:
    return fold(word, rules)[:length]
