from __future__ import annotations

import time

BASE_SCORE = {"same_day": 0.0, "routine": 60.0}
AGING_PER_MINUTE = 2.0


def score(urgency: str, created_at: float, minutes_per_second: float, now: float | None = None) -> float:
    waited_min = ((now or time.monotonic()) - created_at) * minutes_per_second
    return BASE_SCORE[urgency] - AGING_PER_MINUTE * waited_min


def aging_tick(queue, tasks: dict, minutes_per_second: float) -> dict[int, tuple[float, float, int]]:
    now = time.monotonic()
    keys = {}
    for tid in list(tasks):
        t = tasks[tid]
        if tid in queue:
            t.key = (round(score(t.urgency, t.created_at, minutes_per_second, now), 2), t.key[1], t.key[2])
            keys[tid] = t.key
    queue.rebuild(keys)
    return keys
