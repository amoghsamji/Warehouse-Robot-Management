"""Engine: E1 · Owner: Chinmay B Sabarad · Implements: FR6, NFR4, UC5
Charging docks guarded by a counting semaphore.

Design decision: a BoundedSemaphore(N_DOCKS) counts free docks; a lock protects the
"which dock?" choice. A robot that finds the count at 0 waits inside acquire()
(it is suspended and queued in FIFO order, it does not spin). release() is the V()
that wakes the next waiting robot. Occupancy can never exceed N (NFR4), and
BoundedSemaphore raises if anyone releases more than they acquired.
"""

from __future__ import annotations

import asyncio
from collections import deque


class DockPool:
    def __init__(self, docks: dict[str, tuple[int, int]]) -> None:
        self.cells = docks
        self.sem = asyncio.BoundedSemaphore(len(docks))
        self.lock = asyncio.Lock()
        self.free = deque(sorted(docks))
        self.holder: dict[str, str] = {}  # dock -> robot
        self.waiting: deque[str] = deque()
        self.max_seen = 0

    @property
    def count(self) -> int:
        """The semaphore value shown in the UI: number of free docks."""
        return len(self.free)

    async def acquire(self, robot_id: str) -> str:
        """P(): wait for a free dock without spinning, then claim one under the lock."""
        self.waiting.append(robot_id)
        try:
            await self.sem.acquire()
        finally:
            self.waiting.remove(robot_id)
        async with self.lock:
            dock = self.free.popleft()
            self.holder[dock] = robot_id
            self.max_seen = max(self.max_seen, len(self.holder))
            assert len(self.holder) <= len(self.cells), "NFR4 violated"
            return dock

    def release(self, robot_id: str) -> str | None:
        """V(): free the robot's dock and wake the next waiting robot."""
        dock = next((d for d, r in self.holder.items() if r == robot_id), None)
        if dock is None:
            return None
        del self.holder[dock]
        self.free.append(dock)
        self.sem.release()
        return dock

    def to_public(self) -> dict:
        return {"count": self.count, "total": len(self.cells), "holders": dict(self.holder),
                "waiting": list(self.waiting), "cells": {d: list(c) for d, c in self.cells.items()}}
