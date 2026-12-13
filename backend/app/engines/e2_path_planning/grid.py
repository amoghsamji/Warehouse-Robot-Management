from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

from app.core.config import LAYOUT_DIR

Cell = tuple[int, int]

FREE, SHELF, DOCK, PACK, RECEIVING = 0, 1, 2, 3, 4
RACK_MAX_SLOTS, RACK_LEVELS = 12, 4


@dataclass(frozen=True)
class Rack:
    id: str
    zone: str
    row: int
    c0: int
    length: int
    face: str
    access_row: int

    def access_cell(self, slot: int) -> Cell:
        return (self.access_row, self.c0 + slot)


@dataclass
class Grid:
    name: str
    cells: list[list[int]]
    weights: dict[Cell, float] = field(default_factory=dict)

    @classmethod
    def load(cls, name: str, directory: Path = LAYOUT_DIR) -> Grid:
        text = (directory / f"{name}.csv").read_text(encoding="utf-8")
        cells = [[int(x) for x in line.split(",")] for line in text.strip().splitlines()]
        return cls(name, cells)

    @property
    def rows(self) -> int:
        return len(self.cells)

    @property
    def cols(self) -> int:
        return len(self.cells[0])

    def in_bounds(self, cell: Cell) -> bool:
        return 0 <= cell[0] < self.rows and 0 <= cell[1] < self.cols

    def walkable(self, cell: Cell) -> bool:
        return self.in_bounds(cell) and self.cells[cell[0]][cell[1]] != SHELF

    def neighbours(self, cell: Cell) -> list[Cell]:
        r, c = cell
        return [n for n in ((r - 1, c), (r, c + 1), (r + 1, c), (r, c - 1)) if self.walkable(n)]

    def cost(self, a: Cell, b: Cell) -> float:
        return self.weights.get(b, 1.0)

    def cells_with(self, code: int) -> list[Cell]:
        return [(r, c) for r in range(self.rows) for c in range(self.cols) if self.cells[r][c] == code]

    @property
    def docks(self) -> list[Cell]:
        return self.cells_with(DOCK)

    @property
    def pack_cells(self) -> list[Cell]:
        return self.cells_with(PACK)

    @property
    def receiving_cells(self) -> list[Cell]:
        return self.cells_with(RECEIVING)

    @property
    def free_count(self) -> int:
        return sum(v != SHELF for row in self.cells for v in row)

    def validate_connectivity(self) -> tuple[bool, list[Cell]]:
        walk = [(r, c) for r in range(self.rows) for c in range(self.cols) if self.walkable((r, c))]
        if not walk:
            return False, []
        seen = {walk[0]}
        q = deque([walk[0]])
        while q:
            for n in self.neighbours(q.popleft()):
                if n not in seen:
                    seen.add(n)
                    q.append(n)
        missing = [c for c in walk if c not in seen]
        return not missing, missing

    def racks(self) -> list[Rack]:
        racks: list[Rack] = []
        for r in range(self.rows):
            c = 0
            while c < self.cols:
                if self.cells[r][c] != SHELF:
                    c += 1
                    continue
                start = c
                while c < self.cols and self.cells[r][c] == SHELF and c - start < RACK_MAX_SLOTS:
                    c += 1
                face, access = ("S", r + 1) if self.walkable((r + 1, start)) else ("N", r - 1)
                if not self.walkable((access, start)):
                    continue
                zone = "A" if start < self.cols / 2 else "B"
                racks.append(Rack(f"R{len(racks) + 1:02d}", zone, r, start, c - start, face, access))
        return racks

    def areas(self) -> dict[str, list[Cell]]:
        return {"INBOX": self.receiving_cells, "OUTBOX": self.pack_cells, "CHARGING STATION": self.docks}

    def home_cells(self, n: int) -> list[Cell]:
        homes: list[Cell] = []
        for r in range(self.rows - 1, -1, -1):
            row = [c for c in range(self.cols) if self.cells[r][c] == FREE]
            order = [x for pair in zip(row, reversed(row), strict=False) for x in pair]
            for c in dict.fromkeys(order):
                homes.append((r, c))
                if len(homes) == n:
                    return homes
        return homes

    def to_public(self) -> dict:
        return {
            "name": self.name, "rows": self.rows, "cols": self.cols, "cells": self.cells,
            "racks": [r.__dict__ for r in self.racks()], "areas": self.areas(), "docks": self.docks, "pack": self.pack_cells,
            "receiving": self.receiving_cells, "free_cells": self.free_count,
        }


def manhattan(a: Cell, b: Cell) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])
