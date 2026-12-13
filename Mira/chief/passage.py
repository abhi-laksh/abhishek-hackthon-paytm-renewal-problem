"""Group 2: the rider's boarding pass from the ticket desk, visible at question time.

Only mail from tickets@tamarind.example counts. Both sent and received must be at or before the
question. The recipient address is resolved at the SENT time and must belong uniquely to this same
employee (an address can change owners while an email is in transit). The first line must read
exactly `Pass N | Board TRIP | DAY` or `Pass N | Cancel | DAY`. Highest pass number wins; ties go
to the latest sent time. Quoted replies, subjects and other senders prove nothing.
"""
from __future__ import annotations

import re
from datetime import datetime
from typing import List, Optional, Tuple

from . import identity
from .store import Store
from .timeutil import Row, ist_day, ts

TICKET_SENDER = 'tickets@tamarind.example'
FIRST_LINE = re.compile(r'Pass ([0-9]+) \| (?:Board ([A-Za-z0-9]+)|(Cancel)) \| ([0-9]{4}-[0-9]{2}-[0-9]{2})')
Candidate = Tuple[int, datetime, str, Row, Row, Optional[str]]


def parse_first_line(body: str) -> Optional[Tuple[int, Optional[str], str]]:
    """(pass number, trip or None for a cancellation, day), or None if the format is wrong."""
    match = FIRST_LINE.fullmatch(body.split('\n', 1)[0].rstrip('\r'))
    if not match:
        return None
    number, trip, _cancel, day = match.groups()
    return int(number), trip, day


def candidate(store: Store, org: str, staff: str, mail: Row, now: datetime) -> Optional[Candidate]:
    """A valid pass for this employee, ranked as (number, sent, id, mail, recipient alias, trip)."""
    if mail['sender'].strip().lower() != TICKET_SENDER:
        return None
    sent, received = ts(mail['sent']), ts(mail['received'])
    if sent > now or received > now:
        return None
    parsed = parse_first_line(mail['body'])
    if not parsed or parsed[2] != ist_day(now):
        return None
    recipient = identity.resolve(store, org, mail['to'], sent)
    if not recipient or recipient['staff'] != staff:
        return None
    return parsed[0], sent, mail['id'], mail, recipient, parsed[1]


def addresses(store: Store, org: str, staff: str) -> List[str]:
    """Every address this employee has ever held (lower-case, no duplicates)."""
    rows = store.rows('aliases_by_staff', ('staff', org, staff))
    return sorted({row['email'].lower() for row in rows})


def decide(store: Store, org: str, staff: str, now: datetime) -> Optional[Candidate]:
    best = None
    for address in addresses(store, org, staff):
        for mail in store.rows('mail', ('addr', org, address)):
            found = candidate(store, org, staff, mail, now)
            if found and (best is None or found[:3] > best[:3]):
                best = found
    return best


def report(best: Candidate) -> dict:
    return {'mail': best[3]['id'], 'alias': best[4]['id'], 'trip': best[5]}
