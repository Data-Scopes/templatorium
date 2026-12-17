"""The less blind engine on synthetic heads (no data needed)."""
import ast
from pathlib import Path

import pytest

import re

from templatorium import Engine
from templatorium import profile as P

MONTHS = {m: i for i, m in enumerate(["januar", "februar", "maert", "april", "mey", "juni", "juli", "august",
                                      "septemb", "octob", "novemb", "decemb"], 1)}
MONTHS.update({"martij": 3, "martii": 3})
ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50}


def _roman(s: str) -> int:
    v = [ROMAN[c] for c in s if c in ROMAN]
    return sum(-a if i + 1 < len(v) and a < v[i + 1] else a for i, a in enumerate(v))


def session_dates(text, year):
    """A small stand-in for the project's date parser: ``Veneris den xixen. Martij 1627``."""
    out = []
    for m in re.finditer(r"(?i)\b(?:Lunae|Martis|Mercurij|Jovis|Veneris|Sabbathi|Dominica)\s+den\s+([ivxl]+)\w*\.?\s+(\w+)\.?\s+(1\d{3})\.?", text):
        mon = next((n for k, n in MONTHS.items() if m.group(2).lower().startswith(k[:5])), None)
        if mon:
            out.append((m.start(), m.end(), f"{m.group(3)}-{mon:02d}-{_roman(m.group(1).lower()):02d}"))
    return out


NAMES = ["Rantwyck", "Noortwyck", "Kelffken", "Hertevelt", "Haersolte", "Schaffer", "Broersema"]


@pytest.fixture(scope="module")
def eng():
    prof = P.load("attendance_heads_1626_1630.toml")
    prof["channels"]["slots"]["seed"] = []  # no data: names given below
    e = Engine(prof, plugins={prof["channels"]["dates"]["plugin"]: session_dates})
    e.fit(None, seeds={"test": NAMES})
    return e


def kinds(e, t, year=1627):
    return [s.kind for s in e.recognise(t, year=year)]


def test_present_head_with_date_and_names(eng):
    t = "Veneris den xixen. Martij 1627. Present de Heeren Rantwyck, Kelffken, Hertevelt. Ontfangen een missive"
    [s] = eng.recognise(t, year=1627)
    assert s.kind == "present" and s.value["date"] == "1627-03-19"
    assert {"Rantwyck", "Kelffken", "Hertevelt"} <= set(s.slots["names"])


def test_heri_with_tail_stops_at_opener(eng):
    t = "eynde. Praeside et Prasentibus qui heri, exceptis Noortwyck. Is gelesen de requeste van Jan Pieterss."
    [s] = eng.recognise(t)
    assert s.kind == "heri" and s.slots["names"] == ["Noortwyck"] and "gelesen" not in t[s.start:s.end]


def test_anchor_after_blank_line(eng):
    assert kinds(eng, "Brittaigne\n\nPreside et Presentibus qui heri Martis den xviijen.") == ["heri"]


def test_same_day_forms(eng):
    assert kinds(eng, "Praeside et Praesentibus qui hodie Post Prandium") == ["afternoon"]


def test_committee_is_not_attendance(eng):
    assert kinds(eng, "staen de heeren Rantwyck, Kelffken, Hertevelt gecommitteert om te spreken") == []
    assert kinds(eng, "als present synde ter vergaderinge") == []


def test_bare_name_list(eng):
    assert kinds(eng, "Rantwyck, Noortwyck, Kelffken, Hertevelt, Haersolte, Schaffer. Is gelesen") == ["names"]


def test_core_imports_nothing_from_the_repo():
    for p in (Path(__file__).parents[1] / "templatorium").glob("*.py"):
        for n in ast.walk(ast.parse(p.read_text())):
            if isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
                assert not n.module.startswith(("sittings", "data_io")), (p, n.module)
            if isinstance(n, ast.Import):
                assert not any(a.name.startswith(("sittings", "data_io")) for a in n.names), p


def test_month_is_not_a_name(eng):
    [s] = eng.recognise("Nihil Actum Dominica den xven. octob Rantwyck, Noortwyck, Kelffken, Hertevelt, Co. 1628")
    assert s.kind == "names" and "octob" not in s.evidence["slots"][0] and s.slots["names"][0] == "Rantwyck"


def test_in_handen_is_a_committee(eng):
    t = "dat de pointen gestelt sullen worden in handen vande H. Rantwyck Noortwyck, Kelffken, Hertevelt, Haersolte, om"
    assert kinds(eng, t) == []
