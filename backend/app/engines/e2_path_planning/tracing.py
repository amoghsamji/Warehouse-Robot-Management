from __future__ import annotations

from dataclasses import dataclass, field

Cell = tuple[int, int]


@dataclass
class SearchTrace:
    expanded: list[dict] = field(default_factory=list)
    open_sizes: list[int] = field(default_factory=list)

    def expand(self, cell: Cell, g: float, h: float, open_size: int, t: int | None = None) -> None:
        item = {"cell": [cell[0], cell[1]], "g": g, "h": h, "f": g + h}
        if t is not None:
            item["t"] = t
        self.expanded.append(item)
        self.open_sizes.append(open_size)

    def to_public(self) -> dict:
        return {"expanded": self.expanded, "open_sizes": self.open_sizes}
