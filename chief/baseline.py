"""The naive baseline for the benchmark (bench.py). Not used by starter.py.

Same decision modules, so the answers are identical, but the slow path:
- `room()` scans the FULL table and filters by org and room on every call (no room index);
- `task()` scans the full task table;
- no answer cache, so every question is recomputed on every pass, including after one update.
"""
from __future__ import annotations

from collections import defaultdict
from typing import DefaultDict, List, Optional

from .engine import EMPTY, Chief
from .store import ROOM_TABLES, Store
from .timeutil import Row


class ScanStore(Store):
    """A Store that keeps every table as one flat list and answers lookups by full scans."""

    def __init__(self) -> None:
        super().__init__()
        self._flat: DefaultDict[str, List[Row]] = defaultdict(list)

    def add(self, table: str, row: Row) -> bool:
        added = super().add(table, row)
        if added:
            self._flat[table].append(row)
        return added

    def room(self, org: str, room: str, table: str) -> List[Row]:
        return [row for row in self._flat[table] if row['org'] == org and row['room'] == room]

    def task(self, org: str, task_id: str) -> Optional[Row]:
        for row in self._flat['tasks']:
            if row['org'] == org and row['id'] == task_id:
                return row
        return None

    def total_room_records(self) -> int:
        return sum(len(self._flat[table]) for table in ROOM_TABLES)


class BaselineChief(Chief):
    """Computes every answer from scratch: no cache keyed by room version."""

    def answer(self, q: Row) -> dict:
        task = self.store.task(q['org'], q['task'])
        if not task:
            return dict(EMPTY)
        self.computed += 1
        return self._compute(q, task)
