"""Time rules shared by every decision: parse offsets, compare instants, print India time."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import Any, Callable, Dict, Iterable, Optional

Row = Dict[str, Any]
IST = timezone(timedelta(hours=5, minutes=30))


@lru_cache(maxsize=None)
def ts(value: Optional[str]) -> Optional[datetime]:
    """Parse an ISO timestamp with its offset. Cached: the same strings repeat across questions."""
    return datetime.fromisoformat(value) if value else None


def ist(moment: Optional[datetime]) -> Optional[str]:
    """India time to the minute, e.g. 2026-12-14T13:45+05:30."""
    return moment.astimezone(IST).strftime('%Y-%m-%dT%H:%M+05:30') if moment else None


def visible(row: Row, now: datetime) -> bool:
    """A record counts once its `at` has arrived, including that instant."""
    return ts(row['at']) <= now


def latest(rows: Iterable[Row], now: datetime, keep: Callable[[Row], bool]) -> Optional[Row]:
    """The most recent visible row that passes `keep`, or None."""
    best = None
    for row in rows:
        if visible(row, now) and keep(row) and (best is None or ts(row['at']) > ts(best['at'])):
            best = row
    return best
