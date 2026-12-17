"""Dated session heads inside a text ("Mercurij den 19e. Maij 1627", "Veneris den xixen. Martij").

Weekday and month words are a named table (like the spelling rules in ``normalise``); a head counts
only when its weekday agrees with the date. Day numbers Arabic or Roman (j as i), with ordinal
endings (e, en, sten); the year may be left out (``year`` is used then).
"""
from __future__ import annotations

import datetime as dt
import re

TABLES = {
    "latin_weekday_dutch_month": {
        "weekdays": {"lun": 0, "mart": 1, "merc": 2, "jov": 3, "iov": 3, "ven": 4, "sab": 5, "sat": 5, "dom": 6, "sol": 6},
        "weekday_words": "Lunae|Luna|Martis|Mercurij|Mercurii|Jovis|Iovis|Veneris|Sabbathi|Sabbati|Saterdach|Dominica|Solis",
        "months": (("jan", 1), ("feb", 2), ("maer", 3), ("mart", 3), ("mar", 3), ("apr", 4), ("mey", 5), ("mei", 5),
                   ("mai", 5), ("maj", 5), ("jun", 6), ("jul", 7), ("aug", 8), ("sep", 9), ("oct", 10), ("okt", 10),
                   ("nov", 11), ("dec", 12)),
    },
}


def roman(s: str) -> int:
    v = [{"i": 1, "j": 1, "v": 5, "x": 10, "l": 50}[c] for c in s.lower()]
    return sum(-x if k + 1 < len(v) and x < v[k + 1] else x for k, x in enumerate(v))


def _pattern(t: dict) -> re.Pattern:
    return re.compile(rf"\b({t['weekday_words']})\s+den\s+(\d{{1,2}}|[ivxlj]{{1,7}})\w{{0,3}}\.?\s+([A-Za-z]{{3,12}})\.?\s*(1\d{{3}})?", re.I)


def heads(text: str, year: int, table: str = "latin_weekday_dutch_month") -> list[tuple[int, str, str]]:
    """(offset, iso date, head) for every weekday-checked dated head in ``text``."""
    t = TABLES[table]
    out = []
    for m in _pattern(t).finditer(text):
        day = int(m.group(2)) if m.group(2).isdigit() else roman(m.group(2))
        mon = next((n for p, n in t["months"] if m.group(3).lower().startswith(p)), None)
        if not mon:
            continue
        try:
            d = dt.date(int(m.group(4) or year), mon, day)
        except ValueError:
            continue
        if d.weekday() == next(n for p, n in t["weekdays"].items() if m.group(1).lower().startswith(p)):
            out.append((m.start(), d.isoformat(), m.group(0)))
    return out
