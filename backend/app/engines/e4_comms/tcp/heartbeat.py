from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable

OfflineHandler = Callable[[str], Awaitable[None]]


class HeartbeatMonitor:
    def __init__(self, interval_s: float, misses: int, on_offline: OfflineHandler, on_online: OfflineHandler) -> None:
        self.interval_s = interval_s
        self.misses = misses
        self.last_beat: dict[str, float] = {}
        self.offline: set[str] = set()
        self._on_offline, self._on_online = on_offline, on_online
        self._task: asyncio.Task | None = None

    @property
    def timeout_s(self) -> float:
        return self.misses * self.interval_s - 0.05

    async def beat(self, robot_id: str) -> None:
        self.last_beat[robot_id] = time.monotonic()
        if robot_id in self.offline:
            self.offline.discard(robot_id)
            await self._on_online(robot_id)

    def forget(self, robot_id: str) -> None:
        self.last_beat.pop(robot_id, None)
        self.offline.discard(robot_id)

    def age(self, robot_id: str) -> float | None:
        t = self.last_beat.get(robot_id)
        return None if t is None else time.monotonic() - t

    def start(self) -> None:
        self._task = asyncio.create_task(self._watch(), name="heartbeat-monitor")

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()

    async def _watch(self) -> None:
        while True:
            now = time.monotonic()
            for rid, t in list(self.last_beat.items()):
                if rid not in self.offline and now - t > self.timeout_s:
                    self.offline.add(rid)
                    await self._on_offline(rid)
            await asyncio.sleep(0.05)
