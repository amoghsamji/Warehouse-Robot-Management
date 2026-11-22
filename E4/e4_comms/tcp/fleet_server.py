"""Engine: E4 · Owner: Pranav K Chougule · Implements: FR31, NFR18, UC22
Fleet Manager: an asyncio TCP server that every robot process connects to.

Design decision: TCP (not UDP) because telemetry must arrive complete and in
order (NFR18); newline-delimited JSON because it is human-readable in a packet
capture and trivial to parse. A malformed line is logged and discarded, never fatal.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Awaitable, Callable
from typing import Any

from app.core.events import bus

Handler = Callable[[dict[str, Any]], Awaitable[None] | None]


class FleetServer:
    def __init__(self, host: str, port: int) -> None:
        self.host, self.port = host, port
        self.writers: dict[str, asyncio.StreamWriter] = {}
        self.handlers: dict[str, Handler] = {}
        self._server: asyncio.base_events.Server | None = None
        self._pending: set[str] = set()
        self._tick_done = asyncio.Event()
        self._tick_t = -1
        self.messages_in = 0
        self.bad_lines = 0

    def on(self, kind: str, handler: Handler) -> None:
        """Register a handler for a robot->server message type (hello, telemetry, heartbeat, task_done)."""
        self.handlers[kind] = handler

    async def start(self) -> None:
        self._server = await asyncio.start_server(self._serve, self.host, self.port)
        bus.emit("E4", "tcp", f"Fleet Manager listening on TCP {self.host}:{self.port}")

    async def stop(self) -> None:
        for w in list(self.writers.values()):
            w.close()
        if self._server:
            self._server.close()
            await self._server.wait_closed()

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        robot_id: str | None = None
        try:
            while line := await reader.readline():
                try:
                    msg = json.loads(line)
                    kind = msg["type"]
                except (json.JSONDecodeError, KeyError, TypeError):
                    self.bad_lines += 1
                    bus.emit("E4", "bad_line", f"Discarded malformed TCP line ({len(line)} bytes)")
                    continue
                self.messages_in += 1
                if kind == "hello":
                    robot_id = msg["id"]
                    self.writers[robot_id] = writer
                await self._dispatch(kind, msg)
                if kind != "heartbeat":  # heartbeats are acked implicitly by the next tick
                    self._write(writer, {"type": "ack", "of": kind})
        except (ConnectionError, asyncio.IncompleteReadError):
            pass
        finally:
            if robot_id and self.writers.get(robot_id) is writer:
                del self.writers[robot_id]
                self._pending.discard(robot_id)
            writer.close()

    async def _dispatch(self, kind: str, msg: dict[str, Any]) -> None:
        if kind == "telemetry" and msg.get("t") == self._tick_t:
            self._pending.discard(msg["id"])
            if not self._pending:
                self._tick_done.set()
        handler = self.handlers.get(kind)
        if handler:
            res = handler(msg)
            if asyncio.iscoroutine(res):
                await res

    def _write(self, writer: asyncio.StreamWriter, msg: dict[str, Any]) -> None:
        try:
            writer.write((json.dumps(msg) + "\n").encode())
        except (ConnectionError, RuntimeError):
            pass

    def send(self, robot_id: str, msg: dict[str, Any]) -> bool:
        w = self.writers.get(robot_id)
        if w is None or w.is_closing():
            return False
        self._write(w, msg)
        return True

    async def tick(self, t: int, robot_ids: list[str], timeout: float) -> set[str]:
        """Send {"type":"tick","t":t} to every listed robot and wait for their telemetry.

        Returns the robots that did not answer in time (dead or slow); their last
        known position is kept and the heartbeat monitor decides if they are offline.
        """
        self._tick_t = t
        self._pending = {r for r in robot_ids if r in self.writers}
        self._tick_done.clear()
        for r in list(self._pending):
            self.send(r, {"type": "tick", "t": t})
        if self._pending:
            try:
                await asyncio.wait_for(self._tick_done.wait(), timeout)
            except TimeoutError:
                pass
        late, self._pending = set(self._pending), set()
        return late

    def connected(self) -> list[str]:
        return list(self.writers)

    def stats(self) -> dict[str, Any]:
        return {"connected": len(self.writers), "messages_in": self.messages_in, "bad_lines": self.bad_lines, "at": time.time()}
