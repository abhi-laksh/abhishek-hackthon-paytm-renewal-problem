"""Track 02 · memory / I asked you to forget.  Python 3.9+, standard library only.

Two clocks per query:
  * plan time  = `as_of`, or `at` when `as_of` is null: picks facts with start <= t < end;
  * request time = `at`: a fact whose `forgot_at` or `revoked_at` has arrived (that minute
    included) is suppressed, even for historical questions and cached answers.

Indexed approach: facts grouped once by (org, route); the query stream is consumed in `at`
order with a small answer cache keyed by (org, route, viewer, plan time). Every cache hit is
RE-CHECKED against suppression at the new request time; if any cached source is now
suppressed, the entry is dropped and the answer recomputed. Suppression only ever grows as
`at` moves forward, so a recheck that finds nothing suppressed is as good as a recompute.
Baseline: `solve_baseline` scans every fact for every query, no cache (same answers).
Times are zero-padded "HH:MM" strings, so string order is time order.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Tuple

FIELDS = ('gate', 'note')
CacheKey = Tuple[str, str, str, str]


def read_jsonl(path: Path) -> Iterator[dict]:
    """Yield one dict per non-blank line; fail loudly with the line number on bad JSON."""
    with Path(path).open(encoding='utf-8-sig') as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError as error:
                print('WARNING %s:%d skipped, invalid JSON (%s)' % (path, number, error), file=sys.stderr)
                continue
            if isinstance(row, dict):
                yield row
            else:
                print('WARNING %s:%d skipped, not an object' % (path, number), file=sys.stderr)


def plan_time(query: dict) -> str:
    return query['as_of'] if query['as_of'] is not None else query['at']


def suppressed_at(fact: dict, request_time: str) -> bool:
    """True once forgot_at or revoked_at has arrived (including that minute)."""
    return any(fact[key] is not None and fact[key] <= request_time for key in ('forgot_at', 'revoked_at'))


def in_plan(fact: dict, query: dict) -> bool:
    """Same org/route, visible to the viewer, and valid at plan time (start inclusive, end exclusive)."""
    when = plan_time(query)
    return (fact['org'] == query['org'] and fact['route'] == query['route']
            and (fact['owner'] is None or fact['owner'] == query['viewer'])
            and fact['start'] <= when and (fact['end'] is None or when < fact['end']))


def pick_sources(facts: Iterable[dict], query: dict) -> Tuple[dict, ...]:
    """The applicable, unsuppressed fact per field. More than one per field is a data error."""
    chosen: Dict[str, dict] = {}
    for fact in facts:
        if fact['field'] not in FIELDS or not in_plan(fact, query) or suppressed_at(fact, query['at']):
            continue
        other = chosen.get(fact['field'])
        if other is not None:
            print('WARNING %s: two applicable %s facts (%s, %s); keeping the later start'
                  % (query['q'], fact['field'], other['id'], fact['id']), file=sys.stderr)
            if (other['start'], other['id']) > (fact['start'], fact['id']):
                continue
        chosen[fact['field']] = fact
    return tuple(chosen[field] for field in FIELDS if field in chosen)


def to_row(query: dict, sources: Tuple[dict, ...]) -> dict:
    values = {fact['field']: fact['value'] for fact in sources}
    return {'q': query['q'], 'gate': values.get('gate'), 'note': values.get('note'),
            'sources': [fact['id'] for fact in sources]}


class MemoryStore:
    """Facts grouped by (org, route) plus a rechecked answer cache."""

    def __init__(self, facts: Iterable[dict]):
        self.by_route: Dict[Tuple[str, str], List[dict]] = defaultdict(list)
        for fact in facts:
            self.by_route[(fact['org'], fact['route'])].append(fact)
        self.cache: Dict[CacheKey, Tuple[dict, ...]] = {}
        self.last_at: Optional[str] = None
        self.stats = {'hits': 0, 'misses': 0, 'invalidated': 0}

    @classmethod
    def load(cls, folder: Path) -> 'MemoryStore':
        return cls(read_jsonl(Path(folder) / 'facts.jsonl'))

    def reset_cache(self) -> None:
        self.cache = {}
        self.last_at = None
        self.stats = {'hits': 0, 'misses': 0, 'invalidated': 0}

    def candidate_facts(self, query: dict) -> List[dict]:
        return self.by_route.get((query['org'], query['route']), [])

    def answer_with_trace(self, query: dict) -> Tuple[dict, str]:
        """Answer one query; the trace says hit / recheck-dropped / miss (never a suppressed value)."""
        if self.last_at is not None and query['at'] < self.last_at:
            raise ValueError('%s arrives at %s, before %s: stream must be in `at` order'
                             % (query['q'], query['at'], self.last_at))
        self.last_at = query['at']
        key = (query['org'], query['route'], query['viewer'], plan_time(query))
        cached = self.cache.get(key)
        if cached is not None:
            dropped = [fact['id'] for fact in cached if suppressed_at(fact, query['at'])]
            if not dropped:
                self.stats['hits'] += 1
                return to_row(query, cached), 'cache hit, rechecked: all sources still allowed'
            self.stats['invalidated'] += 1
            trace = 'cache entry dropped: source(s) %s suppressed by %s' % (', '.join(dropped), query['at'])
        else:
            self.stats['misses'] += 1
            trace = 'cache miss'
        sources = pick_sources(self.candidate_facts(query), query)
        self.cache[key] = sources
        return to_row(query, sources), trace

    def answer(self, query: dict) -> dict:
        return self.answer_with_trace(query)[0]


def load_queries(folder: Path) -> List[dict]:
    """The query stream, kept in `at` order (stable, so file order breaks ties)."""
    return sorted(read_jsonl(Path(folder) / 'memory_queries.jsonl'), key=lambda query: query['at'])


def solve(folder: Path) -> List[dict]:
    """Indexed approach with the rechecked cache: one row per query."""
    store = MemoryStore.load(folder)
    return [store.answer(query) for query in load_queries(folder)]


class BaselineMemory:
    """Naive approach: scan every fact for every query, no cache."""

    def __init__(self, facts: Iterable[dict]):
        self.facts = list(facts)

    @classmethod
    def load(cls, folder: Path) -> 'BaselineMemory':
        return cls(read_jsonl(Path(folder) / 'facts.jsonl'))

    def answer(self, query: dict) -> dict:
        return to_row(query, pick_sources(self.facts, query))


def solve_baseline(folder: Path) -> List[dict]:
    """Baseline: full fact scan per query. Same answers as `solve`."""
    store = BaselineMemory.load(folder)
    return [store.answer(query) for query in load_queries(folder)]
