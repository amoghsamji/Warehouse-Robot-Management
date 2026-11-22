"""Engine: E2 · Owner: Amogh Samji · Implements: FR14, NFR7, UC10
Deadlock = a cycle in the wait-for graph; broken with the wait-die rule.

Design decision 11: every waiting robot waits for at most ONE robot (the one
holding the cell it needs), so the wait-for graph has out-degree <= 1. Cycle
detection is then just pointer following: start anywhere, follow "waits for"
links, and a cycle exists iff we come back to a node on the current walk. Each node
is visited once, so it is O(R), DFS specialised to out-degree 1.
Design decision 12: wait-die, not wound-wait. In wait-die the YOUNGER robot (latest
task_started) yields: it drops its bookings, steps aside and replans, keeping its
original timestamp so it cannot starve. Wound-wait was rejected because the older
robot would pre-empt a robot that may be moving, which is unsafe for real AGVs.
"""

from __future__ import annotations


def find_cycle(waits_for: dict[str, str | None]) -> list[str] | None:
    """FR14: return one cycle (in wait order) or None. O(R) pointer following."""
    done: set[str] = set()
    for start in waits_for:
        if start in done:
            continue
        walk: dict[str, int] = {}  # node -> position on the current walk
        order: list[str] = []
        node: str | None = start
        while node is not None and node not in done and node not in walk:
            walk[node] = len(order)
            order.append(node)
            node = waits_for.get(node)
        done.update(order)
        if node is not None and node in walk:
            return order[walk[node]:]
    return None


def choose_victim(cycle: list[str], task_started: dict[str, float | None]) -> str:
    """Wait-die: the youngest robot (latest task_started) yields. Ties broken by id."""
    return max(cycle, key=lambda r: (task_started.get(r) or 0.0, r))
