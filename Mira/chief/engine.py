"""Runs the four decisions for one question, with a version-checked cache for live updates.

Each cached answer remembers the version of every index key it read (the login address, the
rider, each address the rider held and its other owners, the trip). A later question with the
same org, login and time reuses the answer only if none of those versions moved; otherwise it is
recomputed. A replayed duplicate changes no version, so nothing is recomputed.
"""
from __future__ import annotations

from typing import Dict, Set, Tuple

from . import decision, identity, note, passage
from .store import Key, Store
from .timeutil import Row, ts

GROUPS = ('identity', 'passage', 'decision', 'note')
EMPTY = {group: None for group in GROUPS}


class Chief:
    def __init__(self, store: Store) -> None:
        self.store = store
        self._cache: Dict[Tuple[str, str, str], Tuple[Tuple[Tuple[Key, int], ...], dict]] = {}
        self.computed = 0  # answers actually computed (cache misses), for the demo and benchmark

    def answer(self, q: Row) -> dict:
        key = (q['org'], q['login'].strip().lower(), ts(q['at']).isoformat())
        hit = self._cache.get(key)
        if hit and all(self.store.version[k] == v for k, v in hit[0]):
            return hit[1]
        result, deps = self._compute(q['org'], key[1], q)
        self._cache[key] = (tuple((k, self.store.version[k]) for k in deps), result)
        self.computed += 1
        return result

    def _address_deps(self, org: str, address: str, deps: Set[Key]) -> None:
        """An address's answer depends on its own records and on the active flag of each owner."""
        deps.add(('addr', org, address))
        for row in self.store.rows('aliases', ('addr', org, address)):
            deps.add(('staff', org, row['staff']))

    def _compute(self, org: str, login: str, q: Row) -> Tuple[dict, Set[Key]]:
        store, now, deps = self.store, ts(q['at']), set()
        self._address_deps(org, login, deps)
        alias = identity.decide(store, org, login, now)
        if alias is None:
            return dict(EMPTY), deps
        staff = alias['staff']
        deps.add(('staff', org, staff))
        for address in passage.addresses(store, org, staff):
            self._address_deps(org, address, deps)
        result = dict(EMPTY, identity=identity.report(alias))
        best = passage.decide(store, org, staff, now)
        if best is None:
            return result, deps
        result['passage'] = passage.report(best)
        trip = result['passage']['trip']
        if trip is None:
            return result, deps  # a cancellation keeps its proof; no trip means no gate and no note
        deps.add(('trip', org, trip))
        result['decision'] = decision.decide(store, org, trip, now)
        result['note'] = note.decide(store, org, staff, now)
        return result, deps
