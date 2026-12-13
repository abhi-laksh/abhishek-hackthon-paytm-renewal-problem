"""Price lines such as 'Fleet | INR 4,00,000 | month', converted to whole rupees.

Tolerated: any capitalisation, INR / Rs / the rupee sign, a '.00' paise part, and 'per month' or
'/ month'. A line that looks like a price but cannot be read exactly is reported by `problems`, so
the caller can warn and leave the price empty instead of silently dropping it.
"""
from __future__ import annotations

import re
import sys
from fractions import Fraction
from typing import Iterable, List, Set, Tuple

CURRENCY = r'(?:INR|Rs\.?|\u20b9)'
LINE = re.compile(r'^[ \t]*(?P<item>[^|\n]+?)[ \t]*\|[ \t]*' + CURRENCY + r'[ \t]*(?P<amount>\d[\d,]*(?:\.\d+)?)[ \t]*'
                  r'\|[ \t]*(?:per[ \t]+|/[ \t]*)?(?P<term>[A-Za-z-]+)[ \t]*$', re.M | re.I)
LOOKS_LIKE_PRICE = re.compile(r'^[^\n]*\|[^\n]*' + CURRENCY + r'[^\n]*$', re.M | re.I)
MONTHS_PER_YEAR = 12
MONTHLY = ('month', 'monthly')
YEARLY = ('year', 'yearly', 'annual', 'annually')
ONE_OFF = ('once', 'one-off', 'one-time')
_warned: Set[str] = set()


def _rupees(text: str) -> Fraction:
    return Fraction(text.replace(',', ''))


def _parse(raw: str):
    found = LINE.match(raw)
    if not found or found['term'].lower() not in MONTHLY + YEARLY + ONE_OFF:
        return None
    amount = _rupees(found['amount'])
    if amount.denominator != 1:
        return None  # paise other than .00: not a whole-rupee price
    return found['item'].strip().lower(), int(amount), found['term'].lower()


def lines(text: str) -> List[Tuple[str, int, str]]:
    """Every readable price line as (item, amount, term), lower-cased."""
    parsed = (_parse(m.group(0)) for m in LOOKS_LIKE_PRICE.finditer(text))
    return [line for line in parsed if line]


def problems(text: str, used: Iterable[str], required: Iterable[str] = ()) -> List[str]:
    """Why a document's price cannot be trusted: an unreadable line for an item we use, or a missing one."""
    used = set(used)
    found = []
    for m in LOOKS_LIKE_PRICE.finditer(text):
        raw = m.group(0).strip()
        item = raw.split('|', 1)[0].strip().lower()
        if _parse(raw) is None and (item in used or not item):
            found.append('unreadable price line %r' % raw)
    have = {item for item, _, _ in lines(text)}
    found += ['no readable %r price line' % name for name in required if name not in have]
    return found


def warn_once(doc_id: str, issues: List[str]) -> None:
    """One stderr warning per document, however many questions read it."""
    if doc_id not in _warned:
        _warned.add(doc_id)
        print('WARNING price left empty: document %s has %s' % (doc_id, '; '.join(issues)), file=sys.stderr)


def yearly(amount: int, term: str) -> int:
    """Recurring cost for one year. One-off charges return 0."""
    if term in MONTHLY:
        return amount * MONTHS_PER_YEAR
    if term in YEARLY:
        return amount
    return 0


def total(text: str, *names: str, recurring: bool = True) -> int:
    """Sum the lines whose item matches a name: yearly if recurring, else the face amount."""
    result = 0
    for item, amount, term in lines(text):
        if item in names:
            result += yearly(amount, term) if recurring else amount
    return result


def round_half_away(value: Fraction) -> int:
    """Nearest integer, halves away from zero."""
    sign = -1 if value < 0 else 1
    return sign * int(abs(value) + Fraction(1, 2))
