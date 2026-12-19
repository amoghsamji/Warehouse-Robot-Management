"""Engine: E1 · Owner: Chinmay B Sabarad · Implements: FR9, FR34 (data)
Dispatch metrics: time to assign, orders per minute, robot utilisation, pick time.
"""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field


@dataclass
class Metrics:
    assign_s: deque = field(default_factory=lambda: deque(maxlen=200))  # intake -> robot matched
    pick_s: deque = field(default_factory=lambda: deque(maxlen=200))  # matched -> shipped
    shipped_at: deque = field(default_factory=lambda: deque(maxlen=500))
    busy_ticks: dict[str, int] = field(default_factory=dict)
    total_ticks: int = 0
    orders_in: int = 0
    idle_signals: int = 0
    wakeups: int = 0
    requeued: int = 0
    rejected: int = 0

    def tick(self, robots) -> None:
        self.total_ticks += 1
        for r in robots:
            if r.online and r.mission not in ("idle", "to_home"):
                self.busy_ticks[r.id] = self.busy_ticks.get(r.id, 0) + 1

    def to_public(self, robots) -> dict:
        now = time.time()
        per_min = sum(1 for t in self.shipped_at if now - t <= 60)
        util = {r.id: round(100 * self.busy_ticks.get(r.id, 0) / max(1, self.total_ticks)) for r in robots}
        avg = lambda xs: round(sum(xs) / len(xs), 2) if xs else None  # noqa: E731
        return {
            "avg_time_to_assign_s": avg(self.assign_s), "avg_pick_s": avg(self.pick_s), "orders_per_minute": per_min,
            "shipped": len(self.shipped_at), "utilisation": util,
            "fleet_utilisation": round(sum(util.values()) / max(1, len(util))), "orders_in": self.orders_in,
            "idle_signals": self.idle_signals, "dispatcher_wakeups": self.wakeups, "requeued": self.requeued, "rejected": self.rejected,
        }
