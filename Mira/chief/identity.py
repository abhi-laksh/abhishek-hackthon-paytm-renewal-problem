"""Group 1: match an address to exactly one active staff member at a given instant."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from .store import Store
from .timeutil import Row, within


def alias_rows(store: Store, org: str, address: str, moment: datetime) -> List[Row]:
    """Alias rows of this organisation for the address (any case) whose interval covers `moment`,
    limited to active staff members."""
    found = []
    for row in store.rows('aliases', ('addr', org, address.lower())):
        person = store.staff(org, row['staff'])
        if person and person.get('active') is True and within(row.get('start'), row.get('end'), moment):
            found.append(row)
    return found


def resolve(store: Store, org: str, address: str, moment: datetime) -> Optional[Row]:
    """The single alias row that owns the address at `moment`, or None when zero or several match."""
    found = alias_rows(store, org, address, moment)
    return found[0] if len(found) == 1 else None


def decide(store: Store, org: str, login: str, now: datetime) -> Optional[Row]:
    """The trusted login's alias row at question time, or None (then every group is null)."""
    return resolve(store, org, login, now)


def report(alias: Row) -> dict:
    return {'staff': alias['staff'], 'alias': alias['id']}
