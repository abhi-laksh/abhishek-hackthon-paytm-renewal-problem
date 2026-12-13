"""Decision 1: the signed agreement, its amendments in effect, and the annual charges."""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Dict, List, Optional, Tuple

from . import money
from .store import Store
from .timeutil import Row, ist, ts, visible

RIDER_ITEMS = ('standby vehicles', 'service credit')
LOT = re.compile(r'Schedule\s+(\S+?)\.(?:\s|$)')
SENDER = re.compile(r'Only offers from\s+(\S+?)\s+count')
DESK = re.compile(r'Write to\s+(\S+?)\s+before\s+(\S+?)\s+to keep')


@dataclass(frozen=True)
class Agreement:
    """What later decisions need from the agreement, beyond the scored fields."""
    source: Row
    lot: Optional[str]
    desk: Optional[str]
    sender: Optional[str]
    cutoff: Optional[datetime]
    current: int


def riders_in_effect(store: Store, org: str, room: str, parent: str, now: datetime) -> List[Row]:
    """Per series, the latest recorded signed copy already in effect."""
    series: Dict[Optional[str], Row] = {}
    for doc in store.room(org, room, 'documents'):
        if doc['kind'] != 'amendment' or doc['parent'] != parent or doc['status'] != 'signed':
            continue
        if not visible(doc, now) or ts(doc['effective']) > now:
            continue
        key = doc.get('series')
        if key not in series or ts(doc['at']) > ts(series[key]['at']):
            series[key] = doc
    return sorted(series.values(), key=lambda d: d['id'])


def decide(store: Store, org: str, task: Row, now: datetime) -> Tuple[Optional[dict], Optional[Agreement]]:
    src = store.docs.get((org, task['source']))
    if not src or src.get('room') != task['room']:
        return None, None
    text = src.get('text') or ''
    lot, sender, desk = LOT.search(text), SENDER.search(text), DESK.search(text)
    riders = riders_in_effect(store, org, task['room'], src['id'], now)
    original = money.total(text, 'fleet')
    current = original + sum(money.total(r.get('text') or '', 'standby vehicles')
                             - money.total(r.get('text') or '', 'service credit') for r in riders)
    issues = [(src['id'], money.problems(text, ('fleet',), required=('fleet',)))]
    issues += [(r['id'], money.problems(r.get('text') or '', RIDER_ITEMS)) for r in riders]
    for doc_id, found in issues:
        if found:
            money.warn_once(doc_id, found)
            original = current = None  # never a guessed charge
    cutoff = ts(desk.group(2)) if desk else None
    result = {
        'source': src['id'],
        'riders': [r['id'] for r in riders],
        'lot': lot.group(1) if lot else None,
        'desk': desk.group(1) if desk else None,
        'cutoff': ist(cutoff),
        'original': original,
        'current': current,
    }
    context = Agreement(source=src, lot=result['lot'], desk=result['desk'],
                        sender=sender.group(1).lower() if sender else None, cutoff=cutoff, current=current)
    return result, context
