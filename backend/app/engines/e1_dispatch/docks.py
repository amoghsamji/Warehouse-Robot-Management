from __future__ import annotations

import asyncio
from collections import deque


class DockPool:
    def __init__(self, docks: dict[str, tuple[int, int]]) -> None:
        self.cells = docks
        self.sem = asyncio.BoundedSemaphore(len(docks))
        self.lock = asyncio.Lock()
        self.free = deque(sorted(docks))
        self.holder: dict[str, str] = {}
        self.waiting: deque[str] = deque()
        self.max_seen = 0

    @property
    def count(self) -> int:
        return len(self.free)

    async def acquire(self, robot_id: str) -> str:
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
