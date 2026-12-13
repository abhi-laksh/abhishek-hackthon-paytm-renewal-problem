"""Decision 3: room policy, Finance and VP sign-offs on the exact quote, and any VP pause."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from .price import Price
from .store import Store
from .timeutil import Row, latest

PAUSE = 'Pause supplier contact'


def vp_accepts(vote: Optional[Row], over_limit: bool) -> bool:
    if not vote:
        return False
    return vote['decision'] == 'exception' if over_limit else vote['decision'] in ('approved', 'exception')


def decide(store: Store, org: str, task: Row, prc: Optional[Price], now: datetime) -> Optional[dict]:
    room = task['room']
    policy = latest(store.room(org, room, 'policy'), now, lambda r: True)
    if not policy:
        return None
    vp, finance = policy['vp'], policy['finance']
    instruction = latest(store.room(org, room, 'chat'), now, lambda r: r.get('writer') == vp and r.get('link') == task['id'])
    over_limit = False
    vp_vote = fin_vote = None
    if prc:
        over_limit = prc.rate > policy['max_bps'] or prc.year_one > policy['year_one_limit']
        votes = store.room(org, room, 'signoffs')
        quote_id = prc.quote['id']
        vp_vote = latest(votes, now, lambda r: r.get('by') == vp and r.get('quote') == quote_id)
        fin_vote = latest(votes, now, lambda r: r.get('by') == finance and r.get('quote') == quote_id)
    finance_ok = bool(fin_vote and fin_vote.get('decision') == 'cleared')
    return {
        'instruction': instruction['id'] if instruction else None,
        'paused': bool(instruction and (instruction.get('text') or '').startswith(PAUSE)),
        'policy': policy['id'],
        'vp': vp_vote['id'] if vp_vote else None,
        'finance': fin_vote['id'] if fin_vote else None,
        'over_limit': over_limit,
        'cleared': finance_ok and vp_accepts(vp_vote, over_limit),
    }
