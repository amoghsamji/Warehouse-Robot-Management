from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable

TickHandler = Callable[[int], Awaitable[None]]


class SimClock:
    def __init__(self, tick_ms: int, on_tick: TickHandler) -> None:
        self.tick_ms = tick_ms
        self.speed = 1.0
        self.t = 0
        self.running = False
        self._on_tick = on_tick
        self._task: asyncio.Task | None = None
        self._lock = asyncio.Lock()

    @property
    def interval_s(self) -> float:
        return self.tick_ms / 1000 / self.speed

    def start_loop(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop(), name="sim-clock")

    async def stop_loop(self) -> None:
        if self._task:
            async with self._lock:
                self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

    async def _loop(self) -> None:
        loop = asyncio.get_running_loop()
        next_at = loop.time()
        while True:
            if self.running:
                await self.step()
                next_at += self.interval_s
                await asyncio.sleep(max(0.0, next_at - loop.time()))
            else:
                next_at = loop.time()
                await asyncio.sleep(0.05)

    async def step(self) -> int:
        async with self._lock:
            self.t += 1
            await self._on_tick(self.t)
            return self.t

    def play(self) -> None:
        self.running = True

    def pause(self) -> None:
        self.running = False

    def set_speed(self, speed: float) -> None:
        self.speed = speed

    def reset(self) -> None:
        self.t = 0
