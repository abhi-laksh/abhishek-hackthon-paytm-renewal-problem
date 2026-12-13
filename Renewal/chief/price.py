"""Decision 2: the latest valid quote, its letter, and the real increase."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from fractions import Fraction
from typing import Optional, Tuple

from . import money
from .agreement import Agreement
from .store import Store
from .timeutil import Row, ts, visible

BASIS_POINTS = 10000
PRICED_ITEMS = ('fleet', 'dispatch', 'mobilisation')


@dataclass(frozen=True)
class Price:
    quote: Row
    rate: Fraction  # exact increase in basis points, before rounding
    year_one: int


def eligible_quote(store: Store, org: str, room: str, doc_id: str, agr: Agreement, now: datetime) -> Optional[Row]:
    doc = store.docs.get((org, doc_id))
    if not doc or doc['room'] != room or doc['kind'] != 'quotation' or doc['status'] != 'issued':
        return None
    if doc['parent'] != agr.source['id'] or doc.get('lot') != agr.lot:
        return None
    if not visible(doc, now) or ts(doc['effective']) > now:
        return None
    if doc.get('access_ends') and now >= ts(doc['access_ends']):
        return None
    return doc


def best_offer(store: Store, org: str, room: str, agr: Agreement, now: datetime) -> Optional[Tuple[Row, Row]]:
    """Highest eligible revision received from the agreement's supplier; latest letter breaks ties."""
    best = None
    if not agr.sender:
        return None  # the agreement names no supplier sender, so no offer can qualify
    for mail in store.room(org, room, 'mail'):
        if mail.get('delivery') != 'received' or not visible(mail, now):
            continue
        if (mail.get('sender') or '').lower() != agr.sender:
            continue
        for doc_id in mail.get('files') or ():
            quote = eligible_quote(store, org, room, doc_id, agr, now)
            if quote:
                rank = (quote.get('revision') or 0, ts(mail['at']))
                if best is None or rank > best[0]:
                    best = (rank, quote, mail)
    return (best[1], best[2]) if best else None


def decide(store: Store, org: str, task: Row, agr: Agreement, now: datetime) -> Tuple[Optional[dict], Optional[Price]]:
    offer = best_offer(store, org, task['room'], agr, now)
    if not offer:
        return None, None
    quote, letter = offer
    text = quote.get('text') or ''
    issues = money.problems(text, PRICED_ITEMS, required=('fleet',))
    if issues or agr.current is None:
        if issues:
            money.warn_once(quote['id'], issues)
        return None, None  # never a guessed price: the price group stays empty, with a warning
    annual = money.total(text, 'fleet') + money.total(text, 'dispatch')
    year_one = annual + money.total(text, 'mobilisation', recurring=False)
    increase = annual - agr.current
    rate = Fraction(BASIS_POINTS * increase, agr.current) if agr.current else Fraction(0)
    result = {
        'quote': quote['id'],
        'letter': letter['id'],
        'annual': annual,
        'increase': increase,
        'bps': money.round_half_away(rate),
        'year_one': year_one,
    }
    return result, Price(quote=quote, rate=rate, year_one=year_one)
