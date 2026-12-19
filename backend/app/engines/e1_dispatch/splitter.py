"""Engine: E1 · Owner: Chinmay B Sabarad · Implements: FR5, UC4
Split a multi-item order into pick tasks.

Design decision: one pick task per bin, grouped by zone. Tasks in different zones
go into the queue together and are matched to different robots, so a 3-zone order
is picked in parallel instead of by one robot walking the whole warehouse.
"""

from __future__ import annotations

from collections import defaultdict

from app.engines.e3_inventory.stock import Allocation


def split_by_zone(allocs: list[Allocation]) -> dict[str, list[Allocation]]:
    groups: dict[str, list[Allocation]] = defaultdict(list)
    for a in allocs:
        groups[a.zone].append(a)
    return dict(sorted(groups.items()))
