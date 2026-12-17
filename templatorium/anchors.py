"""Anchor channel: fixed wording with variants, found HTR-robustly by Marijn Koolen's fuzzy-search."""
from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from fuzzy_search import FuzzyPhraseSearcher, PhraseModel

DEFAULT_CONFIG = {"char_match_threshold": 0.6, "ngram_threshold": 0.5, "levenshtein_threshold": 0.7,
                  "ignorecase": True, "ngram_size": 2, "skip_size": 2}


@dataclass(frozen=True)
class Find:
    label: str
    start: int
    end: int
    score: float  # Levenshtein similarity to the phrase or variant
    string: str
    phrase: str


class Anchors:
    def __init__(self, phrases: list[dict], config: dict | None = None, head_word_min: float = 0.0):
        """``phrases``: fuzzy-search phrase dicts (phrase, label, variants, distractors).
        ``head_word_min``: the find's first word must resemble the first word of the phrase or one of
        its variants this much (a fuzzy ``Present de Heeren`` is not ``weeten de heeren``)."""
        self.phrases = phrases
        self.head_word_min = head_word_min
        self.heads = {p["label"]: {w.split()[0].lower() for w in [p["phrase"], *p.get("variants", [])]} for p in phrases}
        cfg = {**DEFAULT_CONFIG, **(config or {})}
        self.searcher = FuzzyPhraseSearcher(phrase_model=PhraseModel(model=phrases), config=cfg)

    def find(self, text: str) -> list[Find]:
        if not text:
            return []
        # fuzzy-search misses a phrase right after a blank line; same-length spaces keep the offsets
        flat = re.sub(r"\s", " ", text)
        out = []
        for m in self.searcher.find_matches(flat):
            lab = m.label if isinstance(m.label, str) else (m.label_list[0] if m.label_list else "")
            if self.head_word_min and not self._head_ok(lab, m.string):
                continue
            out.append(Find(lab, m.offset, m.end, float(m.levenshtein_similarity), text[m.offset:m.end], m.phrase.phrase_string))
        # overlapping finds of one label: keep the best
        out.sort(key=lambda f: (f.start, -f.score))
        kept: list[Find] = []
        for f in out:
            if kept and kept[-1].label == f.label and f.start < kept[-1].end:
                if f.score > kept[-1].score:
                    kept[-1] = f
                continue
            kept.append(f)
        return kept

    def _head_ok(self, label: str, string: str) -> bool:
        w = (string.split() or [""])[0].lower().strip(" .,:;'")
        return any(SequenceMatcher(None, w, h).ratio() >= self.head_word_min for h in self.heads.get(label, {w}))
