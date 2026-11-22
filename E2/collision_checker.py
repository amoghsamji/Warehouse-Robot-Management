"""Engine: E2 · Owner: Amogh Samji · Implements: NFR6
Independent verifier: replays the positions robots ACTUALLY reported and counts
collisions. It shares no code with the planner, so it can catch planner bugs.

  VERTEX    two robots in the same cell at the same tick
  EDGE      two robots swapped cells between t-1 and t (they passed through each other)
  FOLLOWING a robot entered the cell another robot left in the same tick (safe; informational)
"""

from __future__ import annotations

from dataclasses import dataclass, field

Cell = tuple[int, int]


@dataclass
class Conflict:
    kind: str
    t: int
    robots: tuple[str, str]
    cells: list[Cell]

    def to_public(self) -> dict:
        return {"kind": self.kind, "t": self.t, "robots": list(self.robots), "cells": [list(c) for c in self.cells]}


@dataclass
class CollisionChecker:
    prev: dict[str, Cell] = field(default_factory=dict)
    vertex: int = 0
    edge: int = 0
    following: int = 0
    recent: list[Conflict] = field(default_factory=list)

    @property
    def collisions(self) -> int:
        return self.vertex + self.edge

    def record(self, t: int, positions: dict[str, Cell]) -> list[Conflict]:
        """Check one tick of executed positions against the previous tick."""
        found: list[Conflict] = []
        ids = sorted(positions)
        for i, a in enumerate(ids):
            for b in ids[i + 1:]:
                if positions[a] == positions[b]:
                    found.append(Conflict("VERTEX", t, (a, b), [positions[a]]))
                elif a in self.prev and b in self.prev and self.prev[a] == positions[b] and self.prev[b] == positions[a]:
                    found.append(Conflict("EDGE", t, (a, b), [positions[a], positions[b]]))
                elif b in self.prev and positions[a] == self.prev[b] and self.prev.get(a) != positions[a]:
                    self.following += 1
        self.vertex += sum(c.kind == "VERTEX" for c in found)
        self.edge += sum(c.kind == "EDGE" for c in found)
        self.recent = (found + self.recent)[:50]
        self.prev = dict(positions)
        return found

    def reset(self) -> None:
        self.prev.clear()
        self.vertex = self.edge = self.following = 0
        self.recent.clear()


def verify_paths(paths: dict[str, list[tuple[int, Cell]]]) -> list[Conflict]:
    """Offline check of planned timed paths (robots park on their last cell). Used by tests and the benchmark."""
    if not paths:
        return []
    t_end = max(p[-1][0] for p in paths.values() if p)
    t_start = min(p[0][0] for p in paths.values() if p)
    checker = CollisionChecker()
    out: list[Conflict] = []
    for t in range(t_start, t_end + 1):
        pos = {}
        for rid, p in paths.items():
            cell = p[0][1]
            for tt, c in p:
                if tt > t:
                    break
                cell = c
            pos[rid] = cell
        out += checker.record(t, pos)
    return out
