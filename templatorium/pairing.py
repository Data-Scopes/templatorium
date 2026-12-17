"""Pairing text: words, a learned word table and cosine (from republic_sittings' pairing pilot).

A unit (an HTR resolution) and a candidate (an edition summary) rarely share their words: the
summary is modern and abstract, the unit period spelling and formulaic. ``learn_lexicon`` learns
from aligned pairs which unit words turn up with which candidate words (requeste → rekest,
ontfangen → ontvangen, missive → brief); ``carry`` turns a unit's words into candidate words
through that table; ``cos`` compares. Weights (idf) are the caller's: they depend on the corpus.
"""
from __future__ import annotations

import math
import re
from collections import Counter, defaultdict

WORD = re.compile(r"[a-zà-ÿ]{3,}")
STOP_DUTCH_17C = frozenset("""
den der des het een van voor ende en int inde opde vande vant met aen aan tot ten ter uit uyt
die dat dit deze dese welke welcke zijn sijn syn is wordt worden werd werden heeft hebben hadden
als om op in bij by na nae ook oock niet geen sal zal zullen sullen zij sy hij hy hem haar haer
hun haere hare deses dezes zelve selve mede alsoo also ofte of maar maer daer daar hier wie wat
""".split())


def norm(w: str) -> str:
    """17th-century spelling, lightly folded; then a 6-letter stem (the pilot's folding)."""
    w = w.lower().replace("ij", "y").replace("ck", "k").replace("gh", "g").replace("ae", "a")
    w = w.replace("uy", "ui").replace("ff", "f").replace("th", "t").replace("c", "k")
    return w[:6]


def toks(text: str, stop: frozenset[str] = STOP_DUTCH_17C) -> list[str]:
    return [norm(w) for w in WORD.findall(str(text or "").lower()) if w not in stop]


def learn_lexicon(pairs: list[tuple[list[str], list[str]]], min_co: int = 3, top: int = 5) -> dict[str, dict[str, float]]:
    """unit word → {candidate word: weight}, from words that keep turning up in the same pair.

    Association is co-occurrence over pairs against chance (a Dice-like score, ``c(h,e) /
    sqrt(c(h)·c(e))``); identical stems always map to themselves with weight 1 (in ``carry``)."""
    ch: Counter = Counter()
    ce: Counter = Counter()
    co: Counter = Counter()
    for h, e in pairs:
        hs, es = set(h), set(e)
        ch.update(hs)
        ce.update(es)
        for a in hs:
            for b in es:
                co[a, b] += 1
    n = len(pairs)
    out: dict[str, dict[str, float]] = defaultdict(dict)
    for (a, b), c in co.items():
        if c < min_co or a == b:
            continue
        if c <= 2 * ch[a] * ce[b] / n:  # chance: c(h)·c(e)/n; keep only clearly above it
            continue
        out[a][b] = c / math.sqrt(ch[a] * ce[b])
    return {a: dict(sorted(m.items(), key=lambda kv: (-kv[1], kv[0]))[:top]) for a, m in out.items()}  # ties by word: deterministic


def carry(h: list[str], table: dict[str, dict[str, float]]) -> Counter:
    """The unit's words as candidate words: itself (1.0) plus what the table carries it into."""
    v: Counter = Counter()
    for a in h:
        v[a] += 1.0
        for b, w in table.get(a, {}).items():
            v[b] += w
    return v


def cos(u: dict[str, float], v: dict[str, float]) -> float:
    if not u or not v:
        return 0.0
    dot = sum(x * v.get(k, 0.0) for k, x in u.items())
    nu = math.sqrt(sum(x * x for x in u.values()))
    nv = math.sqrt(sum(x * x for x in v.values()))
    return dot / (nu * nv) if nu and nv else 0.0
