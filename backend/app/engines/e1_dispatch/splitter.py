from __future__ import annotations

from collections import defaultdict

from app.engines.e3_inventory.stock import Allocation


def split_by_zone(allocs: list[Allocation]) -> dict[str, list[Allocation]]:
    groups: dict[str, list[Allocation]] = defaultdict(list)
    for a in allocs:
        groups[a.zone].append(a)
    return dict(sorted(groups.items()))
