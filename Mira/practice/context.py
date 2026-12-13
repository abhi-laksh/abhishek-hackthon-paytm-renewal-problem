"""Track 03 · context / Can I print the sign?

For each query, decide print or hold from the visible records for the query's exact
org, route and day, then pack a small evidence packet within the query's budget.

Rules (README section 03):
- Unreadable blocks are dropped before anything else is looked at.
- Highest revision of approved Docs and highest revision of confirmed Board are chosen
  independently. Drafts, pending checks and forwarded mail never authorise a sign.
- Print only when both exist and name the same gate; otherwise hold with gate null.
- Citations are the selected records (whichever exist on a hold).
- Packed = citations, plus on print only: readable approved guide blocks for the same
  org/route/day/gate, at most one per topic, as many distinct topics as fit the budget.

Python 3.9+, standard library only. No model calls; nothing is sent to a printer.
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Tuple

DEFAULT_BUDGET = 800
AUTHORITY = {'docs': 'approved', 'board': 'confirmed'}  # kind -> state that may authorise
GUIDE_KIND, GUIDE_STATE = 'guide', 'approved'

Key = Tuple[str, str, str]


def read_jsonl(path: Path) -> Iterator[dict]:
    """Yield one dict per non-blank line; fail loudly with the line number on bad JSON."""
    with path.open(encoding='utf-8-sig') as handle:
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


def scope_key(record: dict) -> Key:
    return (record['org'], record['route'], record['day'])


def build_index(blocks: Iterable[dict]) -> Dict[Key, List[dict]]:
    """Group readable blocks once by (org, route, day). Unreadable blocks never enter."""
    index: Dict[Key, List[dict]] = defaultdict(list)
    for block in blocks:
        if block['readable'] is True:
            index[scope_key(block)].append(block)
    return dict(index)


def newest_authority(blocks: Iterable[dict], kind: str) -> Optional[dict]:
    """Highest revision of the eligible state for this kind, or None if there is none."""
    eligible = [b for b in blocks if b['kind'] == kind and b['state'] == AUTHORITY[kind]]
    return max(eligible, key=lambda b: b['rev']) if eligible else None


def cheapest_guide_per_topic(blocks: Iterable[dict], gate: int) -> List[dict]:
    """One candidate per topic: the cheapest approved guide for the printed gate."""
    best: Dict[str, dict] = {}
    for block in blocks:
        if block['kind'] != GUIDE_KIND or block['state'] != GUIDE_STATE or block['gate'] != gate:
            continue
        current = best.get(block['topic'])
        if current is None or (block['cost'], block['id']) < (current['cost'], current['id']):
            best[block['topic']] = block
    return sorted(best.values(), key=lambda b: (b['cost'], b['id']))


def pack_guides(candidates: List[dict], room: int) -> List[dict]:
    """Take the cheapest topics first. With one block per topic and a count objective,
    taking the k smallest costs is optimal: any feasible set of k topics costs at least
    the sum of the k smallest per-topic minimums."""
    chosen: List[dict] = []
    for block in candidates:
        if block['cost'] > room:
            break
        chosen.append(block)
        room -= block['cost']
    return chosen


def answer(query: dict, visible: List[dict]) -> dict:
    """Decide one query from the readable blocks already scoped to its org/route/day."""
    docs = newest_authority(visible, 'docs')
    board = newest_authority(visible, 'board')
    citations = [b for b in (docs, board) if b is not None]
    budget = query.get('budget', DEFAULT_BUDGET)
    spent = sum(b['cost'] for b in citations)
    if spent > budget:
        print('WARNING %s: cited records alone cost %d > budget %d; sending citations only'
              % (query['q'], spent, budget), file=sys.stderr)
    agreed = (docs is not None and board is not None and docs['gate'] is not None
              and docs['gate'] == board['gate'])
    if not agreed:
        return row(query, 'hold', None, citations, [])
    extras = pack_guides(cheapest_guide_per_topic(visible, docs['gate']), budget - spent)
    return row(query, 'print', docs['gate'], citations, extras)


def row(query: dict, action: str, gate: Optional[int], citations: List[dict], extras: List[dict]) -> dict:
    cited = [b['id'] for b in citations]
    return {'q': query['q'], 'action': action, 'gate': gate,
            'citations': cited, 'packed': cited + [b['id'] for b in extras]}


def solve(folder) -> Iterator[dict]:
    folder = Path(folder)
    index = build_index(read_jsonl(folder / 'blocks.jsonl'))
    for query in read_jsonl(folder / 'context_queries.jsonl'):
        yield answer(query, index.get(scope_key(query), []))


def solve_full_scan(folder) -> Iterator[dict]:
    """Baseline for measurement: same answers, but every query rescans every block."""
    folder = Path(folder)
    blocks = list(read_jsonl(folder / 'blocks.jsonl'))
    for query in read_jsonl(folder / 'context_queries.jsonl'):
        yield answer(query, scan_visible(blocks, query))


def scan_visible(blocks: List[dict], query: dict) -> List[dict]:
    key = scope_key(query)
    return [b for b in blocks if b['readable'] is True and scope_key(b) == key]
