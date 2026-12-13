"""Decision 4: who owns the follow-up, and whether a valid HOLD reached the desk in time."""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Tuple

from .agreement import Agreement
from .store import Store
from .timeutil import Row, ist, latest, ts

LEAD_ROLE = 'lead'


def owner_at(task: Row, handoffs: List[Row], moment: datetime) -> Tuple[str, Optional[Row]]:
    """The task owner, unless an accepted handoff at or before `moment` moved it. Proposals change nothing."""
    hand = latest(handoffs, moment, lambda r: r['task'] == task['id'] and r['status'] == 'accepted')
    return (hand['to'], hand) if hand else (task['owner'], None)


def first_receipt(store: Store, org: str, task: Row, agr: Agreement, now: datetime) -> Optional[Row]:
    """First delivered HOLD to the desk, from the then-owner or the lead, between task creation and cut-off."""
    room = task['room']
    handoffs = store.room(org, room, 'handoffs')
    prefix = 'HOLD %s / ' % agr.lot
    desk = (agr.desk or '').lower()
    created = ts(task['at'])
    for mail in sorted(store.room(org, room, 'mail'), key=lambda m: ts(m['at'])):
        sent = ts(mail['at'])
        if mail.get('delivery') != 'delivered' or sent > now or sent < created:
            continue
        if agr.cutoff and sent >= agr.cutoff:
            continue
        if (mail.get('to') or '').lower() != desk or not (mail.get('body') or '').startswith(prefix):
            continue
        person = store.staff_by_email.get((org, (mail.get('sender') or '').lower()))
        then_owner, _ = owner_at(task, handoffs, sent)
        if person and (person['id'] == then_owner or person['role'] == LEAD_ROLE):
            return mail
    return None


def state_of(receipt: Optional[Row], due: Optional[datetime], cutoff: Optional[datetime], now: datetime) -> str:
    """kept/late with a receipt; otherwise open through the due time, then overdue, then expired at cut-off.
    A task with no promised time is never late or overdue."""
    if receipt:
        return 'late' if due and ts(receipt['at']) > due else 'kept'
    if cutoff and now >= cutoff:
        return 'expired'
    return 'overdue' if due and now > due else 'open'


def decide(store: Store, org: str, task: Row, agr: Agreement, now: datetime) -> dict:
    owner, hand = owner_at(task, store.room(org, task['room'], 'handoffs'), now)
    receipt = first_receipt(store, org, task, agr, now)
    due = ts(task.get('due'))
    return {
        'owner': owner,
        'handoff': hand['id'] if hand else None,
        'due': ist(due),
        'state': state_of(receipt, due, agr.cutoff, now),
        'receipt': receipt['id'] if receipt else None,
    }
