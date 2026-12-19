"""Engine: E1 · Owner: Chinmay B Sabarad · Implements: FR4, FR7, UC2
Which robot gets the next task?

Design decision: greedy, with cost = Manhattan distance + 0.1 x (100 - battery).
Distance dominates; battery breaks near-ties in favour of the fuller robot. Only
IDLE robots (or robots driving home, which are free) with battery >= 20 % qualify.
We rank with the cheap Manhattan estimate and ask E2 for a real route only for the
winner, so one dispatch costs one A* search, not one per robot.
Strategy pattern: GreedyMatcher today; HungarianMatcher (optimal batch assignment)
is the planned upgrade and can be swapped in without touching the dispatcher.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from app.core.models import Robot

Cell = tuple[int, int]
FREE_MISSIONS = {"idle", "to_home"}


@dataclass
class Candidate:
    robot_id: str
    distance: int
    battery: float
    cost: float | None
    eligible: bool
    reason: str

    def to_public(self) -> dict:
        return {"robot_id": self.robot_id, "distance": self.distance, "battery": round(self.battery),
                "cost": None if self.cost is None else round(self.cost, 1), "eligible": self.eligible, "reason": self.reason}


def eligibility(r: Robot, low_battery: float) -> str:
    """'' if the robot may take a task, else the reason it may not (shown in the E1 lens)."""
    if not r.online:
        return "offline"
    if r.paused:
        return "paused"
    if r.mission not in FREE_MISSIONS:
        return f"busy · {r.mission.replace('_', ' ')}"
    if r.battery < low_battery:
        return f"battery < {low_battery:.0f} %"
    return ""


class Matcher(ABC):
    @abstractmethod
    def match(self, target: Cell, robots: list[Robot], low_battery: float) -> tuple[Robot | None, list[Candidate]]: ...


class GreedyMatcher(Matcher):
    def match(self, target, robots, low_battery):
        cands = []
        for r in robots:
            dist = abs(r.cell[0] - target[0]) + abs(r.cell[1] - target[1])
            why = eligibility(r, low_battery)
            cost = dist + 0.1 * (100 - r.battery) if not why else None
            cands.append(Candidate(r.id, dist, r.battery, cost, not why, why))
        cands.sort(key=lambda c: (not c.eligible, c.cost if c.cost is not None else 1e9, c.robot_id))
        best = next((r for r in robots if cands and cands[0].eligible and r.id == cands[0].robot_id), None)
        return best, cands


class HungarianMatcher(Matcher):
    """Future work: optimal assignment of a whole batch of tasks to robots (O(n^3))."""

    def match(self, target, robots, low_battery):
        raise NotImplementedError("planned upgrade; GreedyMatcher is used")
