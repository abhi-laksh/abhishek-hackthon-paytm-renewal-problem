"""Group 3: which gate, from the transport sheet and the boarding staff's confirmation.

For the same organisation, trip and day, take the highest visible approved sheet revision and the
highest visible confirmed marshal revision independently. A record is visible from its `at`
(inclusive) until its `access_ends` (exclusive); that is checked before ranking. A later `at`
breaks a revision tie. The gate is given only when both exist and agree; otherwise it is null and
the rider should check with the transport desk. An email's gate or a quoted reply never counts.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from .store import Store
from .timeutil import Row, ist_day, ts, within

ELIGIBLE = {'sheet': 'approved', 'marshal': 'confirmed'}


def best(store: Store, org: str, trip: str, kind: str, now: datetime) -> Optional[Row]:
    day, top, top_rank = ist_day(now), None, None
    for row in store.rows('dispatch', ('trip', org, trip)):
        if row.get('kind') != kind or row.get('status') != ELIGIBLE[kind] or row.get('day') != day:
            continue
        if not within(row['at'], row.get('access_ends'), now):
            continue
        rank = (row.get('revision') or 0, ts(row['at']), row['id'])
        if top is None or rank > top_rank:
            top, top_rank = row, rank
    return top


def decide(store: Store, org: str, trip: str, now: datetime) -> Optional[dict]:
    sheet = best(store, org, trip, 'sheet', now)
    if sheet is None:
        return None
    marshal = best(store, org, trip, 'marshal', now)
    agreed = marshal is not None and marshal.get('gate') == sheet.get('gate')
    return {
        'route': sheet.get('route'),
        'gate': sheet.get('gate') if agreed else None,
        'sheet': sheet['id'],
        'marshal': marshal['id'] if marshal else None,
    }
