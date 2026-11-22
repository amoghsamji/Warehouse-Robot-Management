"""Engine: E1 · Owner: Chinmay B Sabarad · Implements: FR3, NFR3, UC3
Aging: score = base - 2 x minutes_waited, so a waiting routine order keeps rising
in priority until it is served (no starvation behind a stream of urgent orders).

Design decision: recompute every key and heapify every 5 s (O(n)) instead of
re-keying on every change. With a demo time-scale (1 real second = 1 simulated
minute) a routine order (base 60) overtakes a fresh same-day order (base 0) after
30 s, which is the 30-minute bound of NFR3, visible in a 5-minute demo.
"""

from __future__ import annotations

import time

BASE_SCORE = {"same_day": 0.0, "routine": 60.0}
AGING_PER_MINUTE = 2.0


def score(urgency: str, created_at: float, minutes_per_second: float, now: float | None = None) -> float:
    """FR3: the aged score of a task created at `created_at` (time.monotonic seconds)."""
    waited_min = ((now or time.monotonic()) - created_at) * minutes_per_second
    return BASE_SCORE[urgency] - AGING_PER_MINUTE * waited_min


def aging_tick(queue, tasks: dict, minutes_per_second: float) -> dict[int, tuple[float, float, int]]:
    """Recompute every queued task's key and rebuild the heap (heapify, O(n))."""
    now = time.monotonic()
    keys = {}
    for tid in list(tasks):
        t = tasks[tid]
        if tid in queue:
            t.key = (round(score(t.urgency, t.created_at, minutes_per_second, now), 2), t.key[1], t.key[2])
            keys[tid] = t.key
    queue.rebuild(keys)
    return keys
