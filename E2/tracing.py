"""Engine: E2 · Owner: Amogh Samji · Implements: FR17 support (Algorithm Lab)
Optional search trace: records the order cells were expanded with g, h, f, so the
Lab can replay a search step by step.

Design decision: searches take `trace=None` and only call it behind `if trace`, so
production planning pays nothing for this feature (one None check per expansion).
"""

from __future__ import annotations

from dataclasses import dataclass, field

Cell = tuple[int, int]


@dataclass
class SearchTrace:
    expanded: list[dict] = field(default_factory=list)  # [{"cell": [r, c], "g": .., "h": .., "f": .., "t": ..}]
    open_sizes: list[int] = field(default_factory=list)

    def expand(self, cell: Cell, g: float, h: float, open_size: int, t: int | None = None) -> None:
        item = {"cell": [cell[0], cell[1]], "g": g, "h": h, "f": g + h}
        if t is not None:
            item["t"] = t
        self.expanded.append(item)
        self.open_sizes.append(open_size)

    def to_public(self) -> dict:
        return {"expanded": self.expanded, "open_sizes": self.open_sizes}
