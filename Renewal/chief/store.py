"""Holds the record tables, indexed by (org, room).

Each question reads only its own room, so work per question does not grow with company size.
`add` applies one live record: a replayed duplicate is ignored, and only the touched room's
version changes, so only that room's answers are recomputed (see engine.Chief).
"""
from __future__ import annotations

from collections import defaultdict
from typing import DefaultDict, Dict, Iterable, List, Mapping, Optional, Set, Tuple

from .timeutil import Row

TABLES = ('access', 'chat', 'documents', 'handoffs', 'mail', 'policy', 'reminders', 'signoffs', 'staff', 'tasks')
ROOM_TABLES = ('access', 'chat', 'documents', 'handoffs', 'mail', 'policy', 'reminders', 'signoffs', 'tasks')
RoomKey = Tuple[str, str]


class Store:
    def __init__(self) -> None:
        self._rooms: DefaultDict[RoomKey, DefaultDict[str, List[Row]]] = defaultdict(lambda: defaultdict(list))
        self._seen: Set[Tuple[str, str, str]] = set()
        self.version: DefaultDict[RoomKey, int] = defaultdict(int)
        self.tasks: Dict[RoomKey, Row] = {}
        self.docs: Dict[RoomKey, Row] = {}
        self.staff_by_email: Dict[RoomKey, Row] = {}

    @classmethod
    def from_tables(cls, tables: Mapping[str, Iterable[Row]]) -> 'Store':
        store = cls()
        for name in TABLES:
            for row in tables.get(name, ()):
                store.add(name, row)
        return store

    def add(self, table: str, row: Row) -> bool:
        """Apply one record. Returns False for a replayed duplicate (same table, org and id)."""
        key = (table, row['org'], row['id'])
        if key in self._seen:
            return False
        self._seen.add(key)
        if table in ROOM_TABLES:
            room = (row['org'], row['room'])
            self._rooms[room][table].append(row)
            self.version[room] += 1
        if table == 'tasks':
            self.tasks[(row['org'], row['id'])] = row
        elif table == 'documents':
            self.docs[(row['org'], row['id'])] = row
        elif table == 'staff' and row.get('email'):
            self.staff_by_email[(row['org'], row['email'].lower())] = row
        return True

    def room(self, org: str, room: str, table: str) -> List[Row]:
        return self._rooms[(org, room)][table]

    def task(self, org: str, task_id: str) -> Optional[Row]:
        return self.tasks.get((org, task_id))
