"""Slot channel: the variable parts of a kind (names in an attendance head), read as a list of short
items and checked against a vocabulary of seed lists plus what recurs next to anchors (bootstrap)."""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Callable, Iterable

from .normalise import fold, stem

WORD = re.compile(r"[A-Za-zÀ-ÿ']{3,}")
# a list item's character: no comma or sentence stop, but an abbreviation point is fine (Hend: van Heck)
ITEM = r"(?:[^,.;:]|(?<=\b[A-Z])[.:]|(?<=\b[A-Z][a-z])[.:]|(?<=\b[A-Z][a-z]{2})[.:]|(?<=\b[A-Z][a-z]{3})[.:])"


@dataclass(frozen=True)
class Item:
    start: int
    end: int
    text: str
    known: bool


class Vocabulary:
    def __init__(self, stems: Iterable[str] = (), *, rules: str = "dutch_17c", stem_len: int = 6,
                 not_values: Iterable[str] = (), min_len: int = 3, max_words: int = 4):
        self.rules, self.stem_len, self.min_len, self.max_words = rules, stem_len, min_len, max_words
        self.not_values = {fold(w, rules) for w in not_values}
        self.stems = {s for s in stems if len(s) >= min_len and s not in self.not_values}
        self.learned: set[str] = set()

    def stem(self, w: str) -> str:
        return stem(w, self.rules, self.stem_len)

    def add_seed(self, values: Iterable[str]) -> None:
        for v in values:
            for w in WORD.findall(str(v)):
                s = self.stem(w)
                if len(s) >= self.min_len and fold(w, self.rules) not in self.not_values:
                    self.stems.add(s)

    def known(self, item: str) -> bool:
        """An item is a known value when one of its words is. A lowercase word counts only as an item
        on its own (the HTR writes hertevelt), so ``ter`` in a phrase is not Ter Cuylen."""
        ws = WORD.findall(item)
        return bool(ws) and len(ws) <= self.max_words and any(
            self.stem(w) in self.stems | self.learned and fold(w, self.rules) not in self.not_values
            and (w[0].isupper() or len(ws) == 1) for w in ws)

    def bootstrap(self, texts: Iterable[str], anchor_ends: Callable[[str], Iterable[int]], *,
                  learn_min: int = 3, min_len: int = 4, window: int = 400, exclude: Iterable[str] = ()) -> int:
        """Learn values from the short capitalised items right after anchors that recur after
        ``learn_min`` anchors. Returns the number learned."""
        seen: Counter = Counter()
        for t in texts:
            t = str(t or "")
            for e in anchor_ends(t):
                heard = set()
                for item in t[e:e + window].split(",")[:25]:
                    ws = WORD.findall(item)
                    if not ws or len(item.split()) > 3:
                        break  # the list has ended
                    heard |= {self.stem(w) for w in ws if w[0].isupper() and fold(w, self.rules) not in self.not_values}
                seen.update(heard)
        ex = set(exclude)
        self.learned = {s for s, n in seen.items() if n >= learn_min and len(s) >= min_len and s not in ex}
        return len(self.learned)


def read_after(text: str, pos: int, vocab: Vocabulary, *, max_chars: int = 400, lead: str = "",
               stop: Iterable[str] = (), max_words: int = 4) -> list[Item]:
    """The list right after an anchor: comma/ende-separated short items, up to a sentence stop, a
    long item, or a stop word that opens the next text (``Is gelesen``)."""
    seg = text[pos:pos + max_chars]
    m = re.match(rf"\W*(?:{lead})?\W*" if lead else r"\W*", seg, re.I)
    off = m.end() if m else 0
    stop_re = re.compile(rf"^(?:{'|'.join(map(re.escape, stop))})\b") if stop else None
    out: list[Item] = []
    for x in re.finditer(rf"{ITEM}+", seg[off:]):
        a, b = pos + off + x.start(), pos + off + x.end()
        for part in re.finditer(r"(?:(?!\b(?:ende|en|et)\b)[^\n])+", x.group(0)):
            it = part.group(0).strip()
            if not it:
                continue
            if stop_re and stop_re.match(it) or len(it.split()) > max_words:
                return out
            s = a + part.start() + (len(part.group(0)) - len(part.group(0).lstrip()))
            out.append(Item(s, s + len(it), it, vocab.known(it)))
        nxt = text[b:b + 1]
        if nxt != ",":
            break  # a sentence stop ends the list
    return out


def runs(text: str, vocab: Vocabulary, *, min_known: int = 4, share: float = 0.6,
         extra: re.Pattern | None = None) -> list[tuple[int, int, list[Item]]]:
    """Anchorless runs: stretches of ≥4 short comma-separated items, mostly known values, trimmed to
    the first and last known item."""
    out = []
    for m in re.finditer(rf"(?:{ITEM}{{1,40}},\s*){{3,}}{ITEM}{{1,40}}", text):
        items = []
        for x in re.finditer(r"[^,]+", m.group(0)):
            raw = x.group(0)
            if raw.strip():
                a = m.start() + x.start() + len(raw) - len(raw.lstrip())
                items.append(Item(a, a + len(raw.strip()), raw.strip(), vocab.known(raw)))
        flags = [i.known for i in items]
        if not any(flags):
            continue
        lo, hi = flags.index(True), len(flags) - 1 - flags[::-1].index(True)
        inner = items[lo:hi + 1]
        k = sum(i.known for i in inner)
        ext = sum(bool(extra and extra.match(i.text.strip())) for i in inner)
        # the first item may carry the tail of what precedes it (``octob Ploos``): drop leading words that are not values
        f0 = inner[0]
        ws = list(re.finditer(r"\S+", f0.text))
        cut = next((w.start() for w in ws if vocab.known(w.group(0))), 0)
        if cut:
            inner[0] = Item(f0.start + cut, f0.end, f0.text[cut:], True)
        if k >= min_known and (k + ext) / len(inner) >= share:
            out.append((inner[0].start, inner[-1].end, inner))
    return out
