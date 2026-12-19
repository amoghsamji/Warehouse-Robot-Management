"""Event bus: every engine action becomes a structured, human-readable event.

Design decision: one in-process publish/subscribe bus (Observer pattern). Engines
never call the WebSocket directly; E4's hub subscribes and broadcasts. This keeps
E1-E3 testable without a browser (NFR20).

Two kinds of messages flow through it:
  * log events   {type: "event", t, engine, kind, message, data}  -> the story on screen
  * state pushes {type: "robot" | "path" | "queue" | ..., ...}     -> UI state updates
"""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from typing import Any

Subscriber = Callable[[dict[str, Any]], None]


class EventBus:
    def __init__(self, history: int = 500) -> None:
        self._subs: list[Subscriber] = []
        self.log: deque[dict[str, Any]] = deque(maxlen=history)
        self.tick: int = 0  # set by the clock so every event is stamped with the sim tick

    def subscribe(self, fn: Subscriber) -> Callable[[], None]:
        self._subs.append(fn)
        return lambda: self._subs.remove(fn)

    def publish(self, msg: dict[str, Any]) -> None:
        for fn in list(self._subs):
            fn(msg)

    def emit(self, engine: str, kind: str, message: str, **data: Any) -> dict[str, Any]:
        """Publish a log event, e.g. emit("E2", "wait", "R2 waits 1 step · (3,5) held by R1")."""
        ev = {"type": "event", "t": self.tick, "engine": engine, "kind": kind, "message": message, "data": data, "at": time.time()}
        self.log.append(ev)
        self.publish(ev)
        return ev

    def push(self, type_: str, **payload: Any) -> None:
        """Publish a state update for the dashboard (not stored in the log)."""
        self.publish({"type": type_, "t": self.tick, **payload})

    def recent(self, n: int = 100) -> list[dict[str, Any]]:
        return list(self.log)[-n:]

    def clear(self) -> None:
        self.log.clear()


bus = EventBus()
