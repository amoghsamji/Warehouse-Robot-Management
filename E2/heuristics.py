"""Engine: E2 · Owner: Amogh Samji · Implements: FR11 (heuristic), NFR8
Design decision 2: Manhattan distance. On a 4-connected grid with unit steps it is
admissible (never overestimates) and consistent, so A* stays optimal (NFR8) while
expanding far fewer cells than Dijkstra. The others exist for the Lab comparison.
"""

from __future__ import annotations

import math

Cell = tuple[int, int]


def manhattan(a: Cell, b: Cell) -> float:
    """|dr| + |dc|: the exact distance on an empty 4-connected grid. Chosen."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def euclidean(a: Cell, b: Cell) -> float:
    """Straight line: admissible but weaker than Manhattan here, so A* expands more."""
    return math.hypot(a[0] - b[0], a[1] - b[1])


def chebyshev(a: Cell, b: Cell) -> float:
    """max(|dr|, |dc|): suits 8-connected grids; too optimistic for 4-connected ones."""
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def zero(a: Cell, b: Cell) -> float:
    """h = 0 turns A* into Dijkstra."""
    return 0.0


HEURISTICS = {"manhattan": manhattan, "euclidean": euclidean, "chebyshev": chebyshev, "zero": zero}
