from __future__ import annotations

import heapq
import itertools

Key = tuple[float, float, int]


class TaskQueue:
    def __init__(self) -> None:
        self.heap: list[tuple[float, float, int, int]] = []
        self._seq = itertools.count()
        self._live: set[int] = set()

    def ticket(self) -> int:
        return next(self._seq)

    def push(self, task_id: int, key: Key) -> None:
        heapq.heappush(self.heap, (*key, task_id))
        self._live.add(task_id)

    def pop(self) -> tuple[int, Key] | None:
        while self.heap:
            score, deadline, seq, task_id = heapq.heappop(self.heap)
            if task_id in self._live:
                self._live.discard(task_id)
                return task_id, (score, deadline, seq)
        return None

    def peek(self) -> tuple[int, Key] | None:
        while self.heap and self.heap[0][3] not in self._live:
            heapq.heappop(self.heap)
        if not self.heap:
            return None
        s, d, q, tid = self.heap[0]
        return tid, (s, d, q)

    def remove(self, task_id: int) -> None:
        self._live.discard(task_id)

    def rebuild(self, keys: dict[int, Key]) -> None:
        self.heap = [(*keys[tid], tid) for tid in self._live if tid in keys]
        heapq.heapify(self.heap)

    def __contains__(self, task_id: int) -> bool:
        return task_id in self._live

    def __len__(self) -> int:
        return len(self._live)

    def snapshot(self) -> list[dict]:
        live = [e for e in self.heap if e[3] in self._live]
        return [{"index": i, "task_id": e[3], "key": [round(e[0], 1), e[1], e[2]]} for i, e in enumerate(live)]
