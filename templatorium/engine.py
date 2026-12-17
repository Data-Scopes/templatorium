"""The engine: recognise spans of a kind (now) and pair units with candidates (step 3 of the plan).

A span is a cluster of finds within ``gap`` characters: anchors (fuzzy-search), slot lists read after
an anchor, anchorless slot runs, and dates from a plugin. Its kind is the first in the profile's
``kind_order`` that the cluster holds. Everything that differs per context is in the profile.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from . import profile as P
from .anchors import Anchors, Find
from .slots import Item, Vocabulary, read_after, runs


@dataclass(frozen=True)
class Span:
    kind: str
    start: int
    end: int
    score: float
    slots: dict[str, list[str]]
    value: dict[str, Any]  # interpreted values (date)
    evidence: dict[str, Any] = field(default_factory=dict)  # per channel: what matched


@dataclass
class _F:
    start: int
    end: int
    channel: str  # anchors | slots | runs | dates
    label: str
    score: float
    items: list[Item] = field(default_factory=list)
    value: Any = None
    text: str = ""


class Engine:
    def __init__(self, prof: dict, plugins: dict[str, Callable] | None = None):
        """``plugins``: callables by the profile's spec (``module:function``), to use instead of
        importing it (tests, or a profile used outside the project its plugins live in)."""
        self.prof = prof
        self._plugins = plugins or {}
        self.name = prof["profile"]["name"]
        an = prof.get("channels", {}).get("anchors", {})
        self.anchors = Anchors(P.read_json(prof, an["phrases"]), an.get("config"), an.get("head_word_min", 0.0)) if an else None
        sl = prof.get("channels", {}).get("slots", {})
        self.slot_cfg = sl
        self.vocab = Vocabulary(rules=prof.get("normalise", {}).get("rules", "dutch_17c"),
                                stem_len=sl.get("stem_len", 6), not_values=sl.get("not_values", []),
                                max_words=sl.get("max_words", 4))
        dt = prof.get("channels", {}).get("dates", {})
        self.dates: Callable | None = self._plugin(dt["plugin"]) if dt.get("plugin") else None
        self.rec = prof.get("recognise", {})
        rj = prof.get("reject", {})
        self.reject = {k: re.compile(v, re.I if k != "given" else 0) for k, v in rj.items() if isinstance(v, str)}
        self.reject_short = rj.get("short_share", 0.0)
        ex = prof.get("channels", {}).get("slots", {}).get("extra_items")
        self.extra = re.compile(ex, re.I) if ex else None

    @classmethod
    def from_profile(cls, path: str | Path, plugins: dict[str, Callable] | None = None) -> "Engine":
        return cls(P.load(path), plugins)

    def _plugin(self, spec: str) -> Callable:
        return self._plugins[spec] if spec in self._plugins else P.plugin(spec)

    # ---- fit -----------------------------------------------------------------------------------------
    def fit(self, texts: list[str] | None = None, seeds: dict[str, list[str]] | None = None) -> dict[str, int]:
        """Seed lists from plugins (or given), then bootstrap the slot vocabulary from anchored spans."""
        sl = self.slot_cfg
        n_seed = 0
        for spec in sl.get("seed", []):
            vals = self._plugin(spec)()
            self.vocab.add_seed(vals)
            n_seed += len(vals)
        for vals in (seeds or {}).values():
            self.vocab.add_seed(vals)
            n_seed += len(vals)
        learned = 0
        if texts is not None and sl.get("bootstrap", True):
            boot = set(sl.get("bootstrap_labels", []))

            def ends(t: str):
                for f in self._anchor_finds(t):
                    if not boot or f.label in boot:
                        yield f.end
                if self.dates:
                    for _a, b, _v in self.dates(t, None):
                        yield b
            learned = self.vocab.bootstrap(texts, ends, learn_min=sl.get("learn_min", 3),
                                           exclude=sl.get("not_learned", []))
        return {"seed_values": n_seed, "stems": len(self.vocab.stems), "learned": learned}

    # ---- recognise -----------------------------------------------------------------------------------
    def _anchor_finds(self, text: str) -> list[Find]:
        if not self.anchors:
            return []
        if "prefilter" in self.rec and not re.search(self.rec["prefilter"], text, re.I):
            return []
        return self.anchors.find(text)

    def _finds(self, text: str, ctx: dict) -> list[_F]:
        sl = self.slot_cfg
        out: list[_F] = []
        for f in self._anchor_finds(text):
            out.append(_F(f.start, f.end, "anchors", f.label, f.score, text=f.string))
            if f.label in set(sl.get("after_labels", [])):
                items = read_after(text, f.end, self.vocab, lead=sl.get("lead", ""), stop=sl.get("stop", []),
                                   max_words=sl.get("max_words", 4))
                if items:
                    out.append(_F(items[0].start, items[-1].end, "slots", f.label, 1.0, items=items))
        if self.dates:
            for a, b, v in self.dates(text, ctx.get("year")):
                out.append(_F(a, b, "dates", "date", 1.0, value=v, text=text[a:b]))
        if sl.get("runs", False):
            for a, b, items in runs(text, self.vocab, min_known=sl.get("run_min_known", 4),
                                    share=sl.get("run_share", 0.6), extra=self.extra):
                out.append(_F(a, b, "runs", "names", 1.0, items=items))
        return sorted(out, key=lambda f: (f.start, f.end))

    def _rejected_run(self, text: str, a: int, b: int, items: list[Item]) -> bool:
        """A run of names on its own that is a committee or a list of petitioners, not attendance."""
        R = self.reject
        first = text[a:b].split(",", 1)[0]
        before, after, whole = text[max(0, a - 80):a] + first, text[b:b + 20], text[max(0, a - 80):b]
        last = items[-1].text.strip() if items else ""
        if (R.get("before") and R["before"].search(before)) or (R.get("after") and (R["after"].search(after) or R["after"].search(last))) \
                or (R.get("within") and R["within"].search(whole)):
            return True
        parts = [x for x in re.split(r"\s*(?:,|\bende\b|\ben\b|\bet\b)\s*", text[a:b]) if x.strip()]
        short = sum(len(x.split()) <= 2 for x in parts) / max(1, len(parts))
        given = sum(bool(R.get("given") and R["given"].match(x.strip())) for x in parts)
        return short < self.reject_short or given >= 2

    def recognise(self, text: str, **ctx) -> list[Span]:
        t = str(text or "")
        gap = self.rec.get("gap", 40)
        order = self.rec.get("kind_order", [])
        label_kind = self.rec.get("label_kind", {})  # anchor/slot label → kind
        weights = self.rec.get("weights", {"anchors": 1.0, "slots": 1.0, "dates": 1.0})
        min_after = self.rec.get("min_known_after_anchor", 2)
        clusters: list[list[_F]] = []
        for f in self._finds(t, ctx):
            if clusters and f.start <= max(x.end for x in clusters[-1]) + gap:
                clusters[-1].append(f)
            else:
                clusters.append([f])
        out = []
        for c in clusters:
            chans = {f.channel for f in c}
            known = sum(i.known for f in c if f.channel in ("slots", "runs") for i in f.items)
            has_date = "dates" in chans
            anchors = [f for f in c if f.channel == "anchors"]
            kinds = {label_kind.get(f.label, f.label) for f in c if f.channel in ("anchors", "runs", "dates")}
            needs = set(self.rec.get("needs_support", []))  # kinds that alone are a word in running text
            if kinds and kinds <= needs and not has_date and known < min_after:
                continue
            if chans == {"runs"}:
                r = c[0]
                if self._rejected_run(t, r.start, r.end, r.items):
                    continue
            if not (kinds & set(order)):
                continue
            kind = next(k for k in order if k in kinds)
            a, b = min(f.start for f in c), max(f.end for f in c)
            date = next((f.value for f in c if f.channel == "dates" and f.value), None)
            names = list(dict.fromkeys(i.text for f in c if f.channel in ("slots", "runs") for i in f.items if i.known))
            sc = {"anchors": max((f.score for f in anchors), default=0.0),
                  "slots": min(1.0, known / max(1, self.rec.get("full_slots", 4))),
                  "dates": 1.0 if has_date else 0.0}
            on = {k: w for k, w in weights.items() if k in sc}
            score = sum(on[k] * sc[k] for k in on) / max(1e-9, sum(on.values()))
            ev = {"anchors": [(f.label, f.text, round(f.score, 2)) for f in anchors],
                  "slots": names, "dates": [f.text for f in c if f.channel == "dates"],
                  "channels": sorted(chans), "scores": {k: round(v, 2) for k, v in sc.items()}}
            out.append(Span(kind, a, b, round(score, 3), {"names": names}, {"date": date}, ev))
        return out
