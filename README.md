# templatorium

Evidence-based pairing and recognising of formulaic historical text.

Plain tf-idf only sees shared words. Reading a resolution of the States General, a person looks for
the fixed wording (an attendance head, a formula), the variable parts inside it (names, places,
dates, outcome), and where they sit. templatorium scores text the same way, in separate
**channels** that each report what they matched, so every score comes with its evidence:

| channel | what it does |
|---|---|
| `anchors` | fixed wording with variants, found HTR-robustly with Marijn Koolen's [fuzzy-search](https://github.com/marijnkoolen/fuzzy-search) |
| `slots` | the variable parts after an anchor (a list of names), checked against seed lists and against what recurs after anchors (bootstrap) |
| `dates` | date expressions found and interpreted, through a plugin |
| `runs` | anchorless lists of known values (a bare attendance list), with rejection rules for look-alikes (committees, petitioners) |

Two tasks, one engine:

- **recognise**: is this span a kind of text, and what are its variables? (`Engine.recognise`, built)
- **pair**: which of these candidates is this text about? (planned: the word table, contrast within
  the candidates, calibration per set of channels)

What differs per corpus, period or series is a **profile** (TOML plus a fuzzy-search phrase file);
data comes in through plugins named by dotted path, so the engine itself has no data dependencies.

```python
from templatorium import Engine

eng = Engine.from_profile("attendance_heads_1626_1630.toml", plugins={...})  # or let it import them
eng.fit(texts)                      # seed lists + bootstrap the slot vocabulary
for span in eng.recognise(text, year=1627):
    print(span.kind, span.start, span.end, span.score, span.slots, span.value, span.evidence)
```

## Profiles

`templatorium/profiles/attendance_heads_1626_1630.*` is the first, worked example: attendance heads
in the HTR of the States General's resolutions 1626–1630 (`Present de Heeren …`, `Praeside et
Praesentibus qui heri exceptis …`, `qui hodie`, `post prandium`, bare name lists). Its plugins live
in the project that uses it (republic_sittings). On 12,684 resolutions it finds every dated head
the earlier regex detector found, and 53 more, with one false find.

## Text tools for pairing

- `pairing`: tokens with 17th-century Dutch spelling folded, a word table learned from aligned
  pairs (`learn_lexicon`, `carry`), cosine;
- `align`: ordered alignment of two sequences with splits and lumps, human links (`force`,
  `rule_out`) and a conflict list (a human link the alignment drops is listed, never silent);
- `cut`: the `|||CUT|||` marker and finding where a given text begins in noisy HTR;
- `dates`: weekday-checked dated heads ("Mercurij den 19e. Maij 1627"), Arabic and Roman days.

## Status

0.1, in development. MIT licence (`LICENSE`). Design and plan live in the (private) project that
uses it, republic_sittings: `docs/LESS_BLIND_TFIDF_DESIGN.md`, `docs/LESS_BLIND_TFIDF_PLAN.md`.
