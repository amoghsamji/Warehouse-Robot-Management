"""Engine: E4 · Owner: Pranav K Chougule · Implements: FR31, FR32, UC22
The simulated robot: its own OS process with one TCP connection to the Fleet Manager.

Design decision: the robot is dumb on purpose. It follows the timed path it was
given (one cell per tick), reports where it really is, and sends a heartbeat every
second of real time. All intelligence (dispatch, planning, locking) stays on the
server, so killing this process is a faithful "robot failure" (UC23).

Messages (newline-delimited JSON):
  robot -> server: hello, telemetry, heartbeat, task_done
  server -> robot: ack, tick, assign_path, charge, pause
Run:  python -m app.engines.e4_comms.robots.robot_process --id R1 --port 9000 --cell 29,0 --battery 80
"""

from __future__ import annotations

import argparse
import asyncio
import json
from dataclasses import dataclass, field


@dataclass
class RobotBody:
    id: str
    cell: tuple[int, int]
    battery: float
    drain: float = 0.5
    charge_rate: float = 4.0
    path: dict[int, tuple[int, int]] = field(default_factory=dict)  # t -> cell
    task: str | None = None
    last_t: int = -1
    charging: bool = False
    paused: bool = False

    def on_tick(self, t: int) -> bool:
        """Move to path[t] if it exists. Returns True when this tick ends the current path."""
        if self.charging:
            self.battery = min(100.0, self.battery + self.charge_rate)
        if not self.paused and t in self.path:
            nxt = self.path[t]
            if nxt != self.cell:
                self.cell = nxt
                self.battery = max(0.0, self.battery - self.drain)
        done = self.task is not None and t == self.last_t and not self.paused and self.cell == self.path.get(t)
        return done


async def run_robot(robot_id: str, host: str, port: int, cell: tuple[int, int], battery: float,
                    drain: float = 0.5, charge_rate: float = 4.0, heartbeat_s: float = 1.0) -> None:
    body = RobotBody(robot_id, cell, battery, drain, charge_rate)
    reader, writer = await asyncio.open_connection(host, port)

    async def send(msg: dict) -> None:
        writer.write((json.dumps(msg) + "\n").encode())
        await writer.drain()

    async def heartbeats() -> None:
        while True:
            await send({"type": "heartbeat", "id": robot_id})
            await asyncio.sleep(heartbeat_s)

    await send({"type": "hello", "id": robot_id, "cell": list(body.cell), "battery": body.battery})
    hb = asyncio.create_task(heartbeats())
    try:
        while line := await reader.readline():
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = msg.get("type")
            if kind == "tick":
                t = int(msg["t"])
                finished = body.on_tick(t)
                await send({"type": "telemetry", "id": robot_id, "cell": list(body.cell), "battery": round(body.battery, 1), "t": t})
                if finished:
                    await send({"type": "task_done", "id": robot_id, "task": body.task, "t": t})
                    body.task = None
            elif kind == "assign_path":
                body.path = {int(t): (int(r), int(c)) for t, r, c in msg["path"]}
                body.last_t = max(body.path) if body.path else -1
                body.task = msg.get("task")
            elif kind == "charge":
                body.charging = bool(msg.get("on"))
            elif kind == "pause":
                body.paused = bool(msg.get("on"))
    finally:
        hb.cancel()
        writer.close()


def main() -> None:
    from app.aio import run

    p = argparse.ArgumentParser(description="Simulated warehouse robot (one OS process per robot)")
    p.add_argument("--id", required=True)
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=9000)
    p.add_argument("--cell", required=True, help="row,col")
    p.add_argument("--battery", type=float, default=100)
    p.add_argument("--drain", type=float, default=0.5)
    p.add_argument("--charge", type=float, default=4.0)
    p.add_argument("--heartbeat", type=float, default=1.0)
    a = p.parse_args()
    r, c = (int(x) for x in a.cell.split(","))
    try:
        run(run_robot(a.id, a.host, a.port, (r, c), a.battery, a.drain, a.charge, a.heartbeat))
    except (ConnectionError, KeyboardInterrupt):
        pass


if __name__ == "__main__":
    main()
