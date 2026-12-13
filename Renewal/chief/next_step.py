"""Decision 5: the next action and the one reminder per task."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional

from .store import Store
from .timeutil import Row, ist, latest, ts

REMINDER_LEAD = timedelta(minutes=15)


def action_for(appr: Optional[dict], fup: dict) -> str:
    """First applicable row of the guide's table, in order."""
    if fup['receipt']:
        return 'closed'
    if fup['state'] == 'expired':
        return 'escalate'
    if appr and appr['paused']:
        return 'pause_contact'
    if appr and appr['cleared']:
        return 'review_price'
    return 'request_hold'


def decide(store: Store, org: str, task: Row, appr: Optional[dict], fup: dict, now: datetime) -> dict:
    ledger = latest(store.room(org, task['room'], 'reminders'), now, lambda r: r['task'] == task['id'])
    live = ledger if ledger and ledger['status'] == 'open' else None
    if fup['receipt'] or fup['state'] == 'expired':
        ring, reminder = None, ('cancel' if live else 'none')
    else:
        due = ts(task.get('due'))
        ring = due - REMINDER_LEAD if due else None  # kept even when already past: surface it now
        if not live:
            reminder = 'create'
        elif live['owner'] == fup['owner'] and ts(live['due']) == ring:
            reminder = 'keep'
        else:
            reminder = 'replace'
    return {'action': action_for(appr, fup), 'reminder': reminder, 'ring': ist(ring),
            'ledger': ledger['id'] if ledger else None}
