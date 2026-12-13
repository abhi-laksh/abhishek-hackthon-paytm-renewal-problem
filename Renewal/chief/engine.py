"""Runs the five decisions for one question, with a per-room cache for live updates."""
from __future__ import annotations

from typing import Dict, Tuple

from . import agreement, approval, followup, next_step, price
from .store import Store
from .timeutil import Row, latest, ts

GROUPS = ('agreement', 'price', 'approval', 'followup', 'next')
EMPTY = {group: None for group in GROUPS}


class Chief:
    """Answers questions from a Store. Answers are cached by the room's version, so after a
    live update only questions in the touched room are recomputed."""

    def __init__(self, store: Store) -> None:
        self.store = store
        self._cache: Dict[Tuple, dict] = {}
        self.computed = 0  # answers actually computed (cache misses), for the demo

    def answer(self, q: Row) -> dict:
        task = self.store.task(q['org'], q['task'])
        if not task:
            return dict(EMPTY)
        key = (q['org'], q['viewer'], q['task'], q['at'], self.store.version[(q['org'], task['room'])])
        if key not in self._cache:
            self._cache[key] = self._compute(q, task)
            self.computed += 1
        return self._cache[key]

    def _compute(self, q: Row, task: Row) -> dict:
        store, org, now = self.store, q['org'], ts(q['at'])
        grant = latest(store.room(org, task['room'], 'access'), now, lambda r: r['viewer'] == q['viewer'])
        if not grant or grant['state'] != 'grant':
            return dict(EMPTY)  # no current grant: reveal nothing about the task
        agr, agr_ctx = agreement.decide(store, org, task, now)
        if not agr:
            return dict(EMPTY)
        prc, prc_ctx = price.decide(store, org, task, agr_ctx, now)
        appr = approval.decide(store, org, task, prc_ctx, now)
        fup = followup.decide(store, org, task, agr_ctx, now)
        nxt = next_step.decide(store, org, task, appr, fup, now)
        return {'agreement': agr, 'price': prc, 'approval': appr, 'followup': fup, 'next': nxt}
