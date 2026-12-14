from __future__ import annotations


def find_cycle(waits_for: dict[str, str | None]) -> list[str] | None:
    done: set[str] = set()
    for start in waits_for:
        if start in done:
            continue
        walk: dict[str, int] = {}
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
    return max(cycle, key=lambda r: (task_started.get(r) or 0.0, r))
