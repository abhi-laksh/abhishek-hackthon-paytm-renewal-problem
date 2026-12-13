"""Holds the record tables, indexed so one question never scans a whole table.

Indexes (always restricted by organisation, because another organisation may reuse names):
  aliases by (org, lower-case address) and by (org, staff); mail by (org, lower-case recipient);
  staff and notes by (org, staff); dispatch by (org, trip).

`add` applies one live record: an exact replay is ignored, a malformed record is skipped with a
warning. Two different copies of one id are reported, and the winner never depends on arrival order:
the higher revision, then the later time, then a fixed tie-break on the content. A forget is sticky:
once any copy of a note says it was forgotten, no other copy can bring it back. Each record bumps a
version for the keys it touches ('addr', 'staff' or 'trip'), so the engine recomputes only the
answers that read those keys.
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from typing import DefaultDict, Dict, Iterable, List, Mapping, Optional, Tuple

from .timeutil import Row, ts

TABLES = ('staff', 'aliases', 'mail', 'dispatch', 'notes')
REQUIRED = {
    'staff': ('id', 'org', 'staff'),
    'aliases': ('id', 'org', 'staff', 'email'),
    'mail': ('id', 'org', 'sender', 'to', 'sent', 'received', 'body'),
    'dispatch': ('id', 'org', 'trip', 'kind', 'at', 'status', 'day'),
    'notes': ('id', 'org', 'owner', 'start'),
}
TIMES = {  # time fields that must parse when present; a bad one would otherwise null a whole rider
    'aliases': ('start', 'end'), 'mail': ('sent', 'received'), 'dispatch': ('at', 'access_ends'),
    'notes': ('start', 'forgot'),
}
Key = Tuple[str, str, str]  # (kind, org, value), e.g. ('addr', 'TW', 'mira.sen@tamarind.example')


def keys_of(table: str, row: Row) -> List[Key]:
    """The version keys a record belongs to."""
    org = row['org']
    if table == 'aliases':
        return [('addr', org, row['email'].lower()), ('staff', org, row['staff'])]
    if table == 'mail':
        return [('addr', org, row['to'].lower())]
    if table == 'staff':
        return [('staff', org, row['staff'])]
    if table == 'notes':
        return [('staff', org, row['owner'])]
    return [('trip', org, row['trip'])]


class Store:
    def __init__(self) -> None:
        self._index: DefaultDict[Tuple[str, Key], List[Row]] = defaultdict(list)
        self._seen: Dict[Tuple[str, str, str], Row] = {}
        self.version: DefaultDict[Key, int] = defaultdict(int)
        self.skipped = 0
        self.replays = 0

    @classmethod
    def from_tables(cls, tables: Mapping[str, Iterable[Row]]) -> 'Store':
        store = cls()
        for name in TABLES:
            for row in tables.get(name, ()):
                store.add(name, row)
        return store

    def add(self, table: str, row: Row) -> bool:
        """Apply one record. Returns False for a malformed record or an exact replay."""
        if not self._valid(table, row):
            self.skipped += 1
            record_id = row.get('id') if isinstance(row, dict) else None
            print('WARNING skipped a malformed %s record (id %s)%s'
                  % (table, record_id, problem(table, row)), file=sys.stderr)
            return False
        seen_key = (table, row['org'], row['id'])
        old = self._seen.get(seen_key)
        if old == row:
            self.replays += 1
            return False  # exact replay: nothing changes, nothing is recomputed
        if old is not None:
            row = resolve(table, old, row)
            if row == old:
                return False  # the stored copy still wins: nothing changes
            self._place(table, old, remove=True)
        self._seen[seen_key] = row
        self._place(table, row, remove=False)
        return True

    def rows(self, table: str, key: Key) -> List[Row]:
        return self._index.get((table, key), [])

    def staff(self, org: str, staff: str) -> Optional[Row]:
        found = self.rows('staff', ('staff', org, staff))
        return found[-1] if found else None

    @staticmethod
    def _valid(table: str, row: object) -> bool:
        if table not in REQUIRED or not isinstance(row, dict):
            return False
        if not all(isinstance(row.get(field), str) and row[field] for field in REQUIRED[table]):
            return False
        if table == 'staff' and not isinstance(row.get('active'), bool):
            return False
        if table == 'dispatch' and not isinstance(row.get('revision', 0), int):
            return False
        return not bad_times(table, row)

    def _place(self, table: str, row: Row, remove: bool) -> None:
        for key in keys_of(table, row):
            if table == 'aliases' and key[0] == 'staff':
                bucket = self._index[('aliases_by_staff', key)]
            else:
                bucket = self._index[(table, key)]
            if remove:
                bucket[:] = [r for r in bucket if r is not row]
            else:
                bucket.append(row)
            self.version[key] += 1


def _parses(value: object) -> bool:
    """None (absent) is fine; anything else must be a readable ISO time."""
    if value is None:
        return True
    try:
        ts(value)
        return True
    except (TypeError, ValueError):
        return False


def bad_times(table: str, row: Row) -> List[str]:
    return [field for field in TIMES.get(table, ()) if not _parses(row.get(field))]


def problem(table: str, row: object) -> str:
    """Which field made a record malformed, for the warning (never the record's content)."""
    if not isinstance(row, dict) or table not in REQUIRED:
        return ': not a record object'
    missing = [f for f in REQUIRED[table] if not (isinstance(row.get(f), str) and row[f])]
    if missing:
        return ': missing or empty ' + ', '.join(missing)
    if table == 'staff' and not isinstance(row.get('active'), bool):
        return ': active is not true/false'
    if table == 'dispatch' and not isinstance(row.get('revision', 0), int):
        return ': revision is not a whole number'
    return ': unreadable time in ' + ', '.join(bad_times(table, row))


def _rank(row: Row) -> Tuple[int, float, str]:
    """Order-independent preference between two copies of one id."""
    times = [ts(row[f]) for f in ('at', 'received', 'sent', 'start') if row.get(f)]
    revision = row.get('revision') if isinstance(row.get('revision'), int) else 0
    return revision, max(times).timestamp() if times else 0.0, json.dumps(row, sort_keys=True)


def resolve(table: str, old: Row, new: Row) -> Row:
    """Pick between two different copies of one id, and keep any forget that either copy carries."""
    winner = picked = max(old, new, key=_rank)
    if table == 'notes':
        forgets = [r['forgot'] for r in (old, new) if r.get('forgot')]
        if forgets:
            earliest = min(forgets, key=ts)
            if winner.get('forgot') != earliest:
                winner = dict(winner, forgot=earliest)
    print('WARNING %s record %s arrived twice with different content; kept the %s copy%s'
          % (table, new['id'], 'stored' if picked is old else 'new',
             ' and its earliest forget' if table == 'notes' and winner.get('forgot') else ''), file=sys.stderr)
    return winner
