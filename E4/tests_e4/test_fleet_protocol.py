"""E4 robot link: real robot processes over TCP (FR31, FR32, NFR17, NFR18)."""

from __future__ import annotations

import asyncio
import time

import pytest

from app.engines.e4_comms.robots.supervisor import Supervisor
from app.engines.e4_comms.tcp.fleet_server import FleetServer
from app.engines.e4_comms.tcp.heartbeat import HeartbeatMonitor
from tests.conftest import free_port


async def _fleet(mode: str, n: int):
    port = free_port()
    server = FleetServer("127.0.0.1", port)
    seen: dict[str, dict] = {}
    offline_at: dict[str, float] = {}

    async def on_offline(rid: str) -> None:
        offline_at[rid] = time.monotonic()

    async def on_online(rid: str) -> None:
        offline_at.pop(rid, None)

    hb = HeartbeatMonitor(1.0, 3, on_offline, on_online)
    server.on("hello", lambda m: seen.setdefault(m["id"], {}))
    server.on("telemetry", lambda m: seen[m["id"]].update(cell=tuple(m["cell"]), t=m["t"]))
    server.on("heartbeat", lambda m: hb.beat(m["id"]))
    await server.start()
    hb.start()
    sup = Supervisor("127.0.0.1", port, mode=mode)
    for i in range(n):
        sup.spawn(f"R{i + 1}", (0, i), 80)
    for _ in range(100):
        if len(server.connected()) == n:
            break
        await asyncio.sleep(0.05)
    return server, hb, sup, seen, offline_at


@pytest.mark.parametrize("mode", ["inprocess", "process"])
async def test_fr31_robots_follow_timed_path_over_tcp(mode):
    server, hb, sup, seen, _ = await _fleet(mode, 2)
    try:
        assert sorted(server.connected()) == ["R1", "R2"]
        server.send("R1", {"type": "assign_path", "path": [[1, 1, 0], [2, 2, 0], [3, 2, 1]], "task": "demo"})
        await asyncio.sleep(0.1)
        for t in (1, 2, 3):
            late = await server.tick(t, ["R1", "R2"], timeout=2.0)
            assert not late
        assert seen["R1"]["cell"] == (2, 1) and seen["R1"]["t"] == 3
        assert seen["R2"]["cell"] == (0, 1)  # no path: stays put
    finally:
        await sup.kill_all()
        await hb.stop()
        await server.stop()


async def test_nfr18_malformed_line_is_discarded_not_fatal():
    server, hb, sup, seen, _ = await _fleet("inprocess", 1)
    try:
        r, w = await asyncio.open_connection("127.0.0.1", server.port)
        w.write(b"this is not json\n{\"no_type\": 1}\n")
        await w.drain()
        await asyncio.sleep(0.2)
        assert server.bad_lines == 2
        assert not await server.tick(1, ["R1"], timeout=2.0)  # the real robot is unaffected
        w.close()
    finally:
        await sup.kill_all()
        await hb.stop()
        await server.stop()


async def test_nfr17_killed_process_detected_offline_within_3s():
    server, hb, sup, seen, offline_at = await _fleet("process", 1)
    try:
        await asyncio.sleep(1.2)  # a couple of heartbeats arrive
        killed = time.monotonic()
        sup.kill("R1")
        while "R1" not in offline_at and time.monotonic() - killed < 5:
            await asyncio.sleep(0.05)
        assert "R1" in offline_at
        assert offline_at["R1"] - killed <= 3.0
    finally:
        await sup.kill_all()
        await hb.stop()
        await server.stop()
