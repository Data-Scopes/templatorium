"""Ordered alignment of two sequences with splits and lumps, human links, and a conflict list.

Rows (e.g. edition summaries, in date order) and columns (e.g. HTR resolutions, in scan order) are
linked monotonically; both may be skipped. Besides a new pair (gain ``score − min_gain``) a row may
take the next column too (a **split**: one resolution cut in two in the HTR, ``score − split_cost``,
when ``can_split(j−1, j)``), and the next row may share a column (a **lump**: two resolutions in one
HTR unit, ``score − lump_cost``, when ``can_lump(i−1, i)``).

Human verdicts enter as scores: ``force`` sets a link to 1.0, ``rule_out`` removes it. The
alignment keeps order and may still drop a forced link; ``conflicts`` lists every such case, so a
human statement is never overruled without a trace.
"""
from __future__ import annotations

from typing import Callable, Hashable, Iterable, Mapping

Matrix = list[list[float | None]]


def force(S: Matrix, links: Iterable[tuple[int, int]], value: float = 1.0) -> None:
    for i, j in links:
        S[i][j] = value


def rule_out(S: Matrix, links: Iterable[tuple[int, int]]) -> None:
    for i, j in links:
        S[i][j] = None


def align(S: Matrix, *, min_gain: float = 0.05, split_cost: float = 0.10, lump_cost: float = 0.15,
          can_split: Callable[[int, int], bool] = lambda a, b: False,
          can_lump: Callable[[int, int], bool] = lambda a, b: False) -> list[tuple[int, int]]:
    """Links (i, j), monotone in both, maximising the summed gains. ``S[i][j]`` is a score or None."""
    NEG = float("-inf")
    n, m = len(S), len(S[0]) if S else 0
    F = [[0.0] * (m + 1) for _ in range(n + 1)]
    B = [[NEG] * (m + 1) for _ in range(n + 1)]
    pf = [[""] * (m + 1) for _ in range(n + 1)]
    pb = [[""] * (m + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            sc = S[i - 1][j - 1]
            if sc is not None:
                opts = []
                if sc > min_gain:
                    opts.append((F[i - 1][j - 1] + sc - min_gain, "new"))
                if j >= 2 and B[i][j - 1] > NEG and can_split(j - 2, j - 1):
                    opts.append((B[i][j - 1] + sc - split_cost, "split"))
                if i >= 2 and B[i - 1][j] > NEG and can_lump(i - 2, i - 1):
                    opts.append((B[i - 1][j] + sc - lump_cost, "lump"))
                if opts:
                    B[i][j], pb[i][j] = max(opts)
            F[i][j], pf[i][j] = max((F[i - 1][j], "up"), (F[i][j - 1], "left"), (B[i][j], "B"))
    links, i, j, inB = [], n, m, False
    while i and j:
        if not inB:
            mv = pf[i][j]
            if mv == "up":
                i -= 1
            elif mv == "left":
                j -= 1
            else:
                inB = True
            continue
        links.append((i - 1, j - 1))
        mv = pb[i][j]
        if mv == "new":
            i, j, inB = i - 1, j - 1, False
        elif mv == "split":
            j -= 1
        else:
            i -= 1
    return links[::-1]


def conflicts(got: Mapping[Hashable, set], forced: Mapping[Hashable, set], ruled_out: Mapping[Hashable, set],
              same: Callable[[str], str] = lambda x: x) -> list[Hashable]:
    """Keys whose result misses every link a human named (``forced``) or uses one they ruled out.
    ``same`` maps an id to what counts as the same (e.g. a part to its whole)."""
    out = []
    for k in set(forced) | set(ruled_out):
        g = {y for x in got.get(k, set()) for y in (x, same(x))}
        if g & ruled_out.get(k, set()) or (forced.get(k) and not g & forced[k]):
            out.append(k)
    return out
