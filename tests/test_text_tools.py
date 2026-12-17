from templatorium.align import align, conflicts, force, rule_out
from templatorium.cut import MARKER, cuts, find, split_marked
from templatorium.dates import heads
from templatorium.pairing import carry, cos, learn_lexicon, toks


def test_toks_and_table():
    assert toks("Ontfangen een missive vande heeren") == ["ontfan", "missiv", "heeren"]
    pairs = [(["missiv", "x"], ["brief"])] * 4 + [(["y"], ["z"])] * 12
    t = learn_lexicon(pairs)
    assert "brief" in t["missiv"]
    v = carry(["missiv"], t)
    assert v["missiv"] == 1.0 and v["brief"] > 0
    assert cos({"a": 1.0}, {"a": 2.0}) == 1.0


def test_align_split_lump_and_conflicts():
    S = [[0.9, 0.5, None], [None, None, 0.8], [None, None, 0.6]]
    links = align(S, can_split=lambda a, b: (a, b) == (0, 1), can_lump=lambda a, b: (a, b) == (1, 2))
    assert links == [(0, 0), (0, 1), (1, 2), (2, 2)]
    S2 = [[0.9, 0.2], [0.3, 0.9]]
    rule_out(S2, [(0, 0)])
    force(S2, [(1, 0)])
    assert align(S2) == [(1, 0)] or (1, 0) in align(S2)
    assert conflicts({"a": {"r1@x"}}, {"a": {"r1"}}, {}, same=lambda x: x.split("@")[0]) == []
    assert conflicts({"a": {"r2"}}, {"a": {"r1"}}, {}) == ["a"]
    assert conflicts({"a": {"r2"}}, {}, {"a": {"r2"}}) == ["a"]


def test_cut_marker_and_find():
    clean, offs = split_marked(f"Eerste resolutie. {MARKER}Sijnde geremonstreert")
    assert clean == "Eerste resolutie. Sijnde geremonstreert" and offs == [18]
    t = "... den treaty. Sijnde gere-\nmonstreert bij sonderlinge"
    assert find(t, "Sijnde geremonstreert bij") == t.index("Sijnde")
    assert cuts(t, ["Sijnde geremonstreert", "niet hier"]) == [t.index("Sijnde")]


def test_date_heads():
    t = "concept. Mercurij den 19e. Maij 1627 Sijnde gerapporteert; Veneris den xixen. Martij 1627. Present"
    got = [(d, h.split()[0]) for _o, d, h in heads(t, 1627)]
    assert got == [("1627-05-19", "Mercurij"), ("1627-03-19", "Veneris")]
    assert heads("Martis den 19e. Maij 1627", 1627) == []  # weekday disagrees
