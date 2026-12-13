from __future__ import annotations

import math

Cell = tuple[int, int]


def manhattan(a: Cell, b: Cell) -> float:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def euclidean(a: Cell, b: Cell) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def chebyshev(a: Cell, b: Cell) -> float:
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def zero(a: Cell, b: Cell) -> float:
    return 0.0


HEURISTICS = {"manhattan": manhattan, "euclidean": euclidean, "chebyshev": chebyshev, "zero": zero}
