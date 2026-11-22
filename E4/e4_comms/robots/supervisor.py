"""Engine: E4 · Owner: Pranav K Chougule · Implements: FR31 (spawn / kill / pause robots)
Starts each robot as a separate OS process (ROBOT_MODE=process, the demo default)
or as an asyncio task (ROBOT_MODE=inprocess, fast deterministic tests). Both run the
same run_robot() code over the same TCP protocol.
"""

from __future__ import annotations

import asyncio
import subprocess
import sys

from app.core.config import BACKEND_DIR, settings
from app.engines.e4_comms.robots.robot_process import run_robot


class Supervisor:
    def __init__(self, host: str, port: int, mode: str | None = None) -> None:
        self.host, self.port = host, port
        self.mode = mode or settings.robot_mode
        self.procs: dict[str, subprocess.Popen] = {}
        self.tasks: dict[str, asyncio.Task] = {}

    def spawn(self, robot_id: str, cell: tuple[int, int], battery: float) -> int | None:
        """Start one robot. Returns the OS pid in process mode."""
        if self.mode == "process":
            cmd = [sys.executable, "-m", "app.engines.e4_comms.robots.robot_process", "--id", robot_id,
                   "--host", self.host, "--port", str(self.port), "--cell", f"{cell[0]},{cell[1]}",
                   "--battery", str(battery), "--drain", str(settings.battery_drain_per_step),
                   "--charge", str(settings.battery_charge_per_tick), "--heartbeat", str(settings.heartbeat_interval_s)]
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            proc = subprocess.Popen(cmd, cwd=BACKEND_DIR, creationflags=flags)
            self.procs[robot_id] = proc
            return proc.pid
        self.tasks[robot_id] = asyncio.create_task(
            run_robot(robot_id, self.host, self.port, cell, battery, settings.battery_drain_per_step,
                      settings.battery_charge_per_tick, settings.heartbeat_interval_s), name=f"robot-{robot_id}")
        return None

    def kill(self, robot_id: str) -> bool:
        """Hard-kill a robot (the failure demo). Its heartbeats stop; E4 notices within ~3 s."""
        if proc := self.procs.pop(robot_id, None):
            proc.kill()
            return True
        if task := self.tasks.pop(robot_id, None):
            task.cancel()
            return True
        return False

    def pid(self, robot_id: str) -> int | None:
        p = self.procs.get(robot_id)
        return p.pid if p else None

    def alive(self, robot_id: str) -> bool:
        if p := self.procs.get(robot_id):
            return p.poll() is None
        t = self.tasks.get(robot_id)
        return bool(t and not t.done())

    async def kill_all(self) -> None:
        for rid in list(self.procs) + list(self.tasks):
            self.kill(rid)
        await asyncio.sleep(0)
