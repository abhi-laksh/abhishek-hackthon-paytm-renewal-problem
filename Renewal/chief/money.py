"""Price lines such as 'Fleet | INR 4,00,000 | month', converted to whole rupees."""
from __future__ import annotations

import re
from fractions import Fraction
from typing import List, Tuple

LINE = re.compile(r'^[ \t]*(?P<item>[^|\n]+?)[ \t]*\|[ \t]*INR[ \t]*(?P<amount>[\d,]+)[ \t]*\|[ \t]*(?P<term>\w+)', re.M)
MONTHS_PER_YEAR = 12
MONTHLY = ('month', 'monthly')
YEARLY = ('year', 'yearly', 'annual')


def lines(text: str) -> List[Tuple[str, int, str]]:
    """Every price line as (item, amount, term), lower-cased."""
    return [(m['item'].strip().lower(), int(m['amount'].replace(',', '')), m['term'].lower())
            for m in LINE.finditer(text)]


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
        if any(item == name or item.endswith(name) for name in names):
            result += yearly(amount, term) if recurring else amount
    return result


def round_half_away(value: Fraction) -> int:
    """Nearest integer, halves away from zero."""
    sign = -1 if value < 0 else 1
    return sign * int(abs(value) + Fraction(1, 2))
