from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect

from app.core.events import EventBus


def to_json(obj: Any) -> str:
    def default(o: Any):
        if isinstance(o, datetime | date):
            return o.isoformat()
        if isinstance(o, Decimal):
            return float(o)
        if isinstance(o, Enum):
            return o.value
        if isinstance(o, set | tuple):
            return list(o)
        raise TypeError(type(o).__name__)

    return json.dumps(obj, default=default, separators=(",", ":"))


class Hub:
    def __init__(self, bus: EventBus) -> None:
        self.clients: set[asyncio.Queue] = set()
        bus.subscribe(self._on_message)

    def _on_message(self, msg: dict) -> None:
        for q in list(self.clients):
            if q.qsize() < 2000:
                q.put_nowait(msg)

    async def serve(self, ws: WebSocket, snapshot: Callable[[], dict]) -> None:
        await ws.accept()
        q: asyncio.Queue = asyncio.Queue()
        self.clients.add(q)
        try:
            await ws.send_text(to_json({"type": "snapshot", "state": snapshot()}))
            receiver = asyncio.create_task(self._drain(ws))
            while not receiver.done():
                getter = asyncio.create_task(q.get())
                done, _ = await asyncio.wait({getter, receiver}, return_when=asyncio.FIRST_COMPLETED)
                if getter in done:
                    batch = [getter.result()]
                    while not q.empty() and len(batch) < 200:
                        batch.append(q.get_nowait())
                    await ws.send_text(to_json({"type": "batch", "messages": batch}))
                else:
                    getter.cancel()
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            self.clients.discard(q)

    async def _drain(self, ws: WebSocket) -> None:
        try:
            while True:
                await ws.receive_text()
        except (WebSocketDisconnect, RuntimeError):
            return
