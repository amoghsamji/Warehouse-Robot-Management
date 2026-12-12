from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

Cell = tuple[int, int]


class RobotState(StrEnum):
    IDLE = "IDLE"
    ASSIGNED = "ASSIGNED"
    MOVING = "MOVING"
    PICKING = "PICKING"
    CHARGING = "CHARGING"
    OFFLINE = "OFFLINE"
    WAITING = "WAITING"


class OrderStatus(StrEnum):
    QUEUED = "QUEUED"
    ASSIGNED = "ASSIGNED"
    PICKING = "PICKING"
    PICKED = "PICKED"
    SHIPPED = "SHIPPED"
    CANCELLED = "CANCELLED"


class TaskStatus(StrEnum):
    QUEUED = "QUEUED"
    ASSIGNED = "ASSIGNED"
    PICKING = "PICKING"
    PICKED = "PICKED"
    DONE = "DONE"
    CANCELLED = "CANCELLED"


@dataclass
class Robot:
    id: str
    cell: Cell
    home: Cell
    battery: float
    state: RobotState = RobotState.IDLE
    online: bool = False
    paused: bool = False
    task_id: int | None = None
    mission: str = "idle"
    goal: Cell | None = None
    path: list[tuple[int, Cell]] = field(default_factory=list)
    task_started: float | None = None
    urgent: bool = False
    resume: tuple[Cell, str] | None = None
    last_plan: dict | None = None
    last_heartbeat: float = 0.0
    wait_reason: str | None = None
    waiting_for: str | None = None
    dock_id: str | None = None
    picks: int = 0
    busy_ticks: int = 0
    pick_progress: float = 0.0

    def planned_cell(self, t: int) -> Cell:
        last = self.cell
        for tt, c in self.path:
            if tt > t:
                break
            last = c
        return last

    def to_public(self, heartbeat_age: float | None = None) -> dict:
        return {
            "id": self.id, "cell": list(self.cell), "battery": round(self.battery, 1), "state": self.state,
            "online": self.online, "paused": self.paused, "task_id": self.task_id, "mission": self.mission,
            "goal": list(self.goal) if self.goal else None, "home": list(self.home),
            "heartbeat_age": None if heartbeat_age is None else round(heartbeat_age, 1),
            "urgent": self.urgent, "last_plan": self.last_plan,
            "wait_reason": self.wait_reason, "waiting_for": self.waiting_for, "dock_id": self.dock_id,
            "picks": self.picks, "pick_progress": round(self.pick_progress, 2),
            "path": [[t, c[0], c[1]] for t, c in self.path],
        }


@dataclass
class Task:
    id: int
    order_id: int
    product_id: int
    bin_id: str
    qty: int
    zone: str
    key: tuple[float, float, int]
    status: TaskStatus = TaskStatus.QUEUED
    robot_id: str | None = None
    urgency: str = "routine"
    created_at: float = 0.0
    attempts: int = 0
    retry_after_tick: int = 0
    picked_at_tick: int | None = None
    access: Cell = (0, 0)
    product_name: str = ""
    assigned_at: float | None = None


@dataclass
class Order:
    id: int
    customer_id: int
    urgency: str
    deadline: datetime
    status: OrderStatus = OrderStatus.QUEUED
    task_ids: list[int] = field(default_factory=list)
    created_at: float = 0.0
    timeline: list[dict] = field(default_factory=list)


class OrderItemIn(BaseModel):
    product_id: int = Field(gt=0)
    qty: int = Field(gt=0, le=50)


class OrderIn(BaseModel):
    customer_id: int = Field(default=1, gt=0)
    items: list[OrderItemIn] = Field(min_length=1, max_length=10)
    urgency: Literal["same_day", "routine"]
    deadline: datetime | None = None


class RestockIn(BaseModel):
    bin_id: str
    qty: int = Field(gt=0, le=500)


class StrategyIn(BaseModel):
    strategy: Literal["astar", "cooperative_astar", "dijkstra"]


class SpeedIn(BaseModel):
    speed: Literal[0.5, 1, 2, 4]


class SpawnIn(BaseModel):
    count: int = Field(default=1, ge=1, le=5)


class FleetSizeIn(BaseModel):
    robots: int = Field(ge=3, le=8)


class LabSearchIn(BaseModel):
    algorithm: Literal["astar", "dijkstra", "greedy", "bfs"] = "astar"
    start: tuple[int, int]
    goal: tuple[int, int]
    layout: str | None = None


class LabBenchmarkIn(BaseModel):
    sizes: list[int] = Field(default=[10, 20, 30])
    robots: list[int] = Field(default=[2, 4, 8])
    seed: int = 7


class GridIn(BaseModel):
    cells: list[list[int]]


class SqlIn(BaseModel):
    query: str = Field(min_length=1, max_length=2000)
