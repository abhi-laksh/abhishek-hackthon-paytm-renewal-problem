"""The naive baseline for the benchmark (bench.py). Not used by starter.py.

Same decision modules (identity, passage, decision, note) and the same Chief._compute, so the
answers are identical, but the slow path:
- `rows()` scans the FULL table on every lookup and filters by organisation and address, staff or
  trip (no index);
- no answer cache, so every question is recomputed on every pass, including after one update.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Callable, DefaultDict, Dict, List, Set

from .engine import Chief
from .store import Key, Store
from .timeutil import Row

# How a lookup key is matched against one record of each table, without any index.
MATCH: Dict[str, Callable[[Row, Key], bool]] = {
    'aliases': lambda r, k: r['org'] == k[1] and r['email'].lower() == k[2],
    'aliases_by_staff': lambda r, k: r['org'] == k[1] and r['staff'] == k[2],
    'mail': lambda r, k: r['org'] == k[1] and r['to'].lower() == k[2],
    'staff': lambda r, k: r['org'] == k[1] and r['staff'] == k[2],
    'notes': lambda r, k: r['org'] == k[1] and r['owner'] == k[2],
    'dispatch': lambda r, k: r['org'] == k[1] and r['trip'] == k[2],
}
SOURCE = {'aliases_by_staff': 'aliases'}  # the by-staff lookup reads the same alias table


class ScanStore(Store):
    """A Store that keeps every table as one flat list (in load order) and answers by full scans."""

    def __init__(self) -> None:
        super().__init__()
        self._flat: DefaultDict[str, List[Row]] = defaultdict(list)

    def add(self, table: str, row: Row) -> bool:
        old = self._seen.get((table, row.get('org'), row.get('id'))) if isinstance(row, dict) else None
        added = super().add(table, row)
        if added:
            if old is not None:  # a correction replaces the old copy, as in the indexed Store
                self._flat[table] = [r for r in self._flat[table] if r is not old]
            self._flat[table].append(row)
        return added

    def rows(self, table: str, key: Key) -> List[Row]:
        match = MATCH[table]
        return [row for row in self._flat[SOURCE.get(table, table)] if match(row, key)]

    def total_records(self) -> int:
        return sum(len(rows) for rows in self._flat.values())


class BaselineChief(Chief):
    """Computes every answer from scratch: no cache, no dependency tracking."""

    def answer(self, q: Row) -> dict:
        result, _ = self._compute(q['org'], q['login'].strip().lower(), q)
        self.computed += 1
        return result

    def _address_deps(self, org: str, address: str, deps: Set[Key]) -> None:
        """No cache, so no dependencies to record (and no extra scans for them)."""
