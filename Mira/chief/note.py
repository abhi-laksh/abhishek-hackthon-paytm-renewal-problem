"""Group 4: the rider's latest eligible personal note, checked at request time.

A note counts from its `start` (inclusive) until `forgot` (exclusive). Once forgotten it stays out of
the answer, the explanation and any prompt, even if an earlier answer was cached.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from .store import Store
from .timeutil import ts, within


def decide(store: Store, org: str, staff: str, now: datetime) -> Optional[dict]:
    top = None
    for row in store.rows('notes', ('staff', org, staff)):
        if row.get('owner') != staff or not within(row['start'], row.get('forgot'), now):
            continue
        if top is None or (ts(row['start']), row['id']) > (ts(top['start']), top['id']):
            top = row
    return {'source': top['id'], 'text': top.get('text')} if top else None
