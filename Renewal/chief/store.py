"""Holds the record tables, indexed by (org, room).

Each question reads only its own room, so work per question does not grow with company size.
`add` applies one live record: an exact replay is ignored, a corrected record (same id, new
content) replaces the old one, a malformed record is skipped with a warning, and only the touched
room's version changes, so only that room's answers are recomputed (see engine.Chief).
"""
from __future__ import annotations

import sys
from collections import defaultdict
from typing import DefaultDict, Dict, Iterable, List, Mapping, Optional, Set, Tuple

from .timeutil import Row

TABLES = ('access', 'chat', 'documents', 'handoffs', 'mail', 'policy', 'reminders', 'signoffs', 'staff', 'tasks')
ROOM_TABLES = ('access', 'chat', 'documents', 'handoffs', 'mail', 'policy', 'reminders', 'signoffs', 'tasks')
RoomKey = Tuple[str, str]


class Store:
    def __init__(self) -> None:
        self._rooms: DefaultDict[RoomKey, DefaultDict[str, List[Row]]] = defaultdict(lambda: defaultdict(list))
        self._seen: Dict[Tuple[str, str, str], Row] = {}
        self.skipped = 0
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
        if not isinstance(row, dict) or not row.get('org') or not row.get('id') or \
                (table in ROOM_TABLES and not row.get('room')):
            self.skipped += 1
            print('WARNING skipped a %s record without org, id or room: %.80r' % (table, row), file=sys.stderr)
            return False
        key = (table, row['org'], row['id'])
        old = self._seen.get(key)
        if old == row:
            return False  # exact replay: nothing changes, no second reminder
        self._seen[key] = row
        if table in ROOM_TABLES:
            if old is not None:  # a correction: drop the old copy from its room, refresh that room too
                old_room = (old['org'], old.get('room'))
                rows = self._rooms[old_room][table]
                rows[:] = [r for r in rows if r is not old]
                self.version[old_room] += 1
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
