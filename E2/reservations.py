"""Engine: E2 · Owner: Amogh Samji · Implements: FR12, FR13, FR16, UC9
The space-time reservation table shared by every robot.

Design decision 6: a hash map (cell, t) -> robot_id. A conflict check is one O(1)
lookup; a 3-D array would waste T x 900 cells, almost all empty.
Design decision 7: a separate edge set (from, to, t) catches the head-on SWAP that
vertex checks alone miss (two robots trading cells between t-1 and t).
Design decision 8: an idle or stopped robot "parks": its cell is booked from a tick
onward (a rolling horizon), so planners route around it instead of into it.
Design decision 9: one mutex (threading.RLock) guards every read-modify-write, so a
planner and a telemetry update can never interleave.
"""

from __future__ import annotations

import threading
from collections import defaultdict

Cell = tuple[int, int]
TimedPath = list[tuple[int, Cell]]


class ReservationTable:
    def __init__(self, park_horizon: int = 50) -> None:
        self.park_horizon = park_horizon
        self.vertex: dict[tuple[Cell, int], str] = {}
        self.edges: dict[tuple[Cell, Cell, int], str] = {}
        self.parked: dict[Cell, tuple[str, int]] = {}  # cell -> (robot, from_t)
        self._by_robot: dict[str, set[tuple[Cell, int]]] = defaultdict(set)
        self._edges_by_robot: dict[str, set[tuple[Cell, Cell, int]]] = defaultdict(set)
        self._times_at: dict[Cell, set[int]] = defaultdict(set)  # for "is the goal free from t on?"
        self._journal_add: list[list] = []
        self._journal_del: list[list] = []
        self.lock = threading.RLock()

    # ---------- queries ----------

    def holder(self, cell: Cell, t: int) -> str | None:
        """Who owns (cell, t)? A parked robot owns its cell from its park tick onward."""
        owner = self.vertex.get((cell, t))
        if owner:
            return owner
        park = self.parked.get(cell)
        if park and t >= park[1]:
            return park[0]
        return None

    def is_free(self, cell: Cell, t: int, robot: str) -> bool:
        """FR13 vertex check: (cell, t) is free or already ours."""
        owner = self.holder(cell, t)
        return owner is None or owner == robot

    def swap_free(self, frm: Cell, to: Cell, t: int, robot: str) -> bool:
        """FR13 edge check: nobody else moves to -> frm arriving at t (a head-on swap)."""
        owner = self.edges.get((to, frm, t))
        return owner is None or owner == robot

    def free_from(self, cell: Cell, t: int, robot: str) -> bool:
        """Can `robot` stop at `cell` from tick t onward? (needed to accept a goal: we park there)."""
        park = self.parked.get(cell)
        if park and park[0] != robot:
            return False
        return all(self.vertex.get((cell, tt)) == robot for tt in self._times_at.get(cell, ()) if tt >= t)

    def parked_by_others(self, robot: str) -> dict[Cell, str]:
        return {c: r for c, (r, _) in self.parked.items() if r != robot}

    # ---------- updates ----------

    def reserve(self, robot: str, path: TimedPath, park: bool = True) -> None:
        """Book every (cell, t) and every move of a timed path; park on its last cell."""
        with self.lock:
            for i, (t, cell) in enumerate(path):
                self._book(robot, cell, t)
                if i:
                    prev = path[i - 1][1]
                    if prev != cell:
                        key = (prev, cell, t)
                        self.edges[key] = robot
                        self._edges_by_robot[robot].add(key)
            if park and path:
                t_last, last = path[-1]
                self.park(robot, last, t_last)

    def _book(self, robot: str, cell: Cell, t: int) -> None:
        self.vertex[(cell, t)] = robot
        self._by_robot[robot].add((cell, t))
        self._times_at[cell].add(t)
        self._journal_add.append([cell[0], cell[1], t, robot])

    def park(self, robot: str, cell: Cell, from_t: int) -> None:
        """Book `cell` for `robot` from `from_t` on (rolling park horizon)."""
        with self.lock:
            for c, (r, _) in list(self.parked.items()):
                if r == robot:
                    del self.parked[c]
            self.parked[cell] = (robot, from_t)

    def release(self, robot: str, from_t: int = 0, keep_park: bool = False) -> None:
        """Drop a robot's bookings at or after from_t (before replanning or when it goes offline)."""
        with self.lock:
            for key in [k for k in self._by_robot[robot] if k[1] >= from_t]:
                self._unbook(robot, key)
            for key in [k for k in self._edges_by_robot[robot] if k[2] >= from_t]:
                self.edges.pop(key, None)
                self._edges_by_robot[robot].discard(key)
            if not keep_park:
                for c, (r, _) in list(self.parked.items()):
                    if r == robot:
                        del self.parked[c]

    def _unbook(self, robot: str, key: tuple[Cell, int]) -> None:
        if self.vertex.get(key) == robot:
            del self.vertex[key]
            self._times_at[key[0]].discard(key[1])
            self._journal_del.append([key[0][0], key[0][1], key[1]])
        self._by_robot[robot].discard(key)

    def release_until(self, t: int) -> int:
        """FR16: forget bookings older than t as robots advance. Returns how many were freed."""
        with self.lock:
            old = [k for k in self.vertex if k[1] < t]
            for key in old:
                self._unbook(self.vertex[key], key)
            for key in [k for k in self.edges if k[2] < t]:
                robot = self.edges.pop(key)
                self._edges_by_robot[robot].discard(key)
            return len(old)

    def clear(self) -> None:
        with self.lock:
            self.vertex.clear()
            self.edges.clear()
            self.parked.clear()
            self._by_robot.clear()
            self._edges_by_robot.clear()
            self._times_at.clear()
            self._journal_add.clear()
            self._journal_del.clear()

    # ---------- publishing (FR16) ----------

    def flush_diff(self) -> dict:
        """Changes since the last flush, for the dashboard's reservation heatmap."""
        with self.lock:
            diff = {"added": self._journal_add, "removed": self._journal_del}
            self._journal_add, self._journal_del = [], []
            return diff

    def window(self, from_t: int, to_t: int) -> list[list]:
        with self.lock:
            rows = [[c[0], c[1], t, r] for (c, t), r in self.vertex.items() if from_t <= t <= to_t]
            rows += [[c[0], c[1], -1, r] for c, (r, _) in self.parked.items()]
            return rows
