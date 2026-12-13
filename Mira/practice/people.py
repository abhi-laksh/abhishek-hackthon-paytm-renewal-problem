"""Track 01 · people / Which Priya Rao?  Python 3.9+, standard library only.

Resolves a name to one recipient on the caller's own org and route. Nothing is sent.

Indexed approach: the directory is read once and grouped by (org, route), so a lookup
inspects only the rows of that one route (about 53) instead of the whole directory.
Baseline: `solve_baseline` scans every directory row for every query (same answers).

Rules (README section 01):
  * trusted org, caller and route come from the query;
  * only active members (state == "member" and active) of that org and route are eligible;
  * a non-null role restricts eligibility to that role;
  * names compare trimmed and case-insensitive, full name only (no partial match);
  * "me" means the caller, if the caller is in the same eligible set;
  * one eligible match -> "match" + user ID, two or more -> "ask", none -> "none".
"""
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Dict, Iterable, Iterator, List, Optional, Tuple

ME = 'me'
MEMBER_STATE = 'member'
INVITE_STATE = 'invite'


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


def normalise_name(name: Optional[str]) -> str:
    """Trimmed, case-insensitive form used for full-name equality."""
    return (name or '').strip().casefold()


def is_eligible(row: dict, org: str, route: str, role: Optional[str]) -> bool:
    """Active member of the org and route, with the role when one is given."""
    return (row['org'] == org and row['route'] == route
            and row['state'] == MEMBER_STATE and row['active'] is True
            and (role is None or row['role'] == role))


def decide(query: dict, eligible: List[dict]) -> dict:
    """Turn the eligible set into the output row (match / ask / none)."""
    wanted = normalise_name(query['name'])
    if wanted == ME:
        hits = [row['id'] for row in eligible if row['id'] == query['caller']]
    else:
        hits = [row['id'] for row in eligible if normalise_name(row['name']) == wanted]
    hits = sorted(set(hits))  # a replayed row is still one person
    if len(hits) == 1:
        return {'q': query['q'], 'action': 'match', 'user': hits[0]}
    return {'q': query['q'], 'action': 'ask' if hits else 'none', 'user': None}


class Directory:
    """Directory rows grouped once by (org, route)."""

    def __init__(self, rows: Iterable[dict]):
        self.by_route: Dict[Tuple[str, str], List[dict]] = defaultdict(list)
        self.row_count = 0
        for row in rows:
            self.by_route[(row['org'], row['route'])].append(row)
            self.row_count += 1

    @classmethod
    def load(cls, folder: Path) -> 'Directory':
        return cls(read_jsonl(Path(folder) / 'directory.jsonl'))

    def candidate_rows(self, query: dict) -> List[dict]:
        """The only rows a lookup inspects: those on the query's own org and route."""
        return self.by_route.get((query['org'], query['route']), [])

    def lookup(self, query: dict) -> dict:
        candidates = self.candidate_rows(query)
        eligible = [r for r in candidates if is_eligible(r, query['org'], query['route'], query['role'])]
        return decide(query, eligible)

    def lookup_with_trace(self, query: dict) -> dict:
        """Answer plus what the demo shows: rows inspected and a safe distinction to ask about.

        The distinction lists only roles of *eligible* matches, never excluded people.
        """
        candidates = self.candidate_rows(query)
        eligible = [r for r in candidates if is_eligible(r, query['org'], query['route'], query['role'])]
        answer = decide(query, eligible)
        wanted = normalise_name(query['name'])
        same_name = [r for r in eligible if wanted != ME and normalise_name(r['name']) == wanted]
        return {'answer': answer, 'rows_inspected': len(candidates),
                'directory_rows': self.row_count,
                'ask_by_role': sorted({r['role'] for r in same_name}) if answer['action'] == 'ask' else []}

    def deactivate(self, user_id: str) -> 'Directory':
        """Return a new Directory where `user_id` is inactive (the original is unchanged)."""
        rows = (dict(row, active=False) if row['id'] == user_id else row
                for group in self.by_route.values() for row in group)
        return Directory(rows)

    def counts(self, org: str = 'TW') -> dict:
        """Counts for the demo. Orphans and invites are not members."""
        rows = [r for (o, _), group in self.by_route.items() if o == org for r in group]
        members = [r for r in rows if r['state'] == MEMBER_STATE]
        return {'members': len(members),
                'active': sum(1 for r in members if r['active'] is True),
                'deactivated': sum(1 for r in members if r['active'] is not True),
                'invites': sum(1 for r in rows if r['state'] == INVITE_STATE),
                'orphans': sum(1 for r in rows if r['state'] == 'orphan')}


def load_queries(folder: Path) -> List[dict]:
    return list(read_jsonl(Path(folder) / 'people_queries.jsonl'))


def solve(folder: Path) -> List[dict]:
    """Indexed approach: one row per query."""
    directory = Directory.load(folder)
    return [directory.lookup(query) for query in load_queries(folder)]


class BaselineDirectory:
    """Naive approach: keep a flat list and scan every row for every lookup."""

    def __init__(self, rows: Iterable[dict]):
        self.rows = list(rows)

    @classmethod
    def load(cls, folder: Path) -> 'BaselineDirectory':
        return cls(read_jsonl(Path(folder) / 'directory.jsonl'))

    def lookup(self, query: dict) -> dict:
        eligible = [r for r in self.rows if is_eligible(r, query['org'], query['route'], query['role'])]
        return decide(query, eligible)


def solve_baseline(folder: Path) -> List[dict]:
    """Baseline: full directory scan per query. Same answers as `solve`."""
    directory = BaselineDirectory.load(folder)
    return [directory.lookup(query) for query in load_queries(folder)]
