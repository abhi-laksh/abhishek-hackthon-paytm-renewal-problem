"""Track 04 - the 9:00 rush. A simulated scheduler in integer milliseconds (no real waiting).

    python3 solve.py rush data/10000 > out/rush-10000.jsonl            # 24 workers
    python3 solve.py rush data/10000 --workers 20 > out/rush-w20.jsonl  # live change
    python3 rush.py data/1000 --user U00459                            # queue, timeline, one brief
    python3 rush.py data/10000 --baseline > out/rush-baseline.jsonl    # baseline for comparison

Plan, in two phases on one heap of (free_at_ms, worker):
  1. People who opened the app: failed first attempts go first, so their 2 s back-off overlaps
     other full deliveries; then every open user gets a full brief, retries last.
  2. Everyone else: failed first attempts, then as many full briefs as still fit before the
     300 s deadline (longest first), then basic briefs to fill the gaps. The number of full
     briefs starts at the capacity bound and steps down until the simulated plan fits.
Standard library only, Python 3.9+.
"""
import argparse
import heapq
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Dict, Iterable, List, NamedTuple, Optional, Set, Tuple

FULL_MS = 1200
BASIC_MS = 250
FAIL_MS = 400
BACKOFF_MS = 2000
OPEN_DEADLINE_MS = 120_000
FINAL_DEADLINE_MS = 300_000
DURATION = {'full': FULL_MS, 'basic': BASIC_MS}
HOLD_TEXT = "We're still checking your gate. Please ask the transport desk."


class Job(NamedTuple):
    user: str
    route: str
    gate: Optional[int]
    fail_first: bool


class Attempt(NamedTuple):
    user: str
    mode: str
    gate: Optional[int]
    duration: int
    release: int


# ---------- loading ----------

def read_jsonl(path: Path) -> Iterable[dict]:
    with path.open(encoding='utf-8-sig') as handle:
        for number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError as error:
                warn('%s:%d skipped, invalid JSON (%s)' % (path, number, error))
                continue
            if isinstance(row, dict):
                yield row
            else:
                warn('%s:%d skipped, not an object' % (path, number))


def warn(message: str) -> None:
    print('rush: ' + message, file=sys.stderr)


def parse_job(row: dict) -> Optional[Job]:
    gate = row.get('gate')
    valid = (isinstance(row.get('user'), str) and isinstance(row.get('route'), str)
             and isinstance(row.get('fail_first'), bool)
             and (gate is None or (isinstance(gate, int) and not isinstance(gate, bool))))
    if not valid:
        warn('job skipped, malformed: %r' % (row,))
        return None
    return Job(row['user'], row['route'], gate, row['fail_first'])


def load(folder: Path) -> Tuple[Dict[str, Job], Set[str]]:
    """Jobs by user (one delivery each) and the users with any 'open' event."""
    jobs: Dict[str, Job] = {}
    for row in read_jsonl(Path(folder) / 'jobs.jsonl'):
        job = parse_job(row)
        if job and job.user in jobs:
            warn('duplicate job for %s, keeping the first' % job.user)
        elif job:
            jobs[job.user] = job
    opens = {r.get('user') for r in read_jsonl(Path(folder) / 'events.jsonl') if r.get('trigger') == 'open'}
    unknown = opens - set(jobs)
    if unknown:
        warn('%d open events for users with no job, ignored' % len(unknown))
    return jobs, opens & set(jobs)


# ---------- simulation ----------

def place(free: List[Tuple[int, int]], attempts: Iterable[Attempt]) -> Tuple[list, list, Dict[str, int]]:
    """Put each attempt on the earliest free worker. Returns rows, the new heap and end times."""
    heap = list(free)
    heapq.heapify(heap)
    rows, ends = [], {}
    for attempt in attempts:
        free_at, worker = heapq.heappop(heap)
        start = max(free_at, attempt.release)
        end = start + attempt.duration
        rows.append({'user': attempt.user, 'worker': worker, 'start_ms': start,
                     'mode': attempt.mode, 'gate': attempt.gate})
        ends[attempt.user] = end
        heapq.heappush(heap, (end, worker))
    return rows, heap, ends


def failure(job: Job, mode: str) -> Attempt:
    return Attempt(job.user, mode, None, FAIL_MS, 0)


def delivery(job: Job, mode: str, fail_ends: Dict[str, int]) -> Attempt:
    release = fail_ends[job.user] + BACKOFF_MS if job.fail_first else 0
    return Attempt(job.user, mode, job.gate, DURATION[mode], release)


def run_group(free: list, plan: List[Tuple[Job, str]]) -> Tuple[list, list, Dict[str, int]]:
    """Failures first, then deliveries in plan order with retries moved to the end of their mode."""
    fail_rows, heap, fail_ends = place(free, [failure(j, m) for j, m in plan if j.fail_first])
    ordered = sorted(plan, key=lambda item: (item[1] != 'full', item[0].fail_first))
    rows, heap, ends = place(heap, [delivery(j, m, fail_ends) for j, m in ordered])
    return fail_rows + rows, heap, ends


# ---------- choosing modes ----------

def rest_order(jobs: List[Job]) -> List[Job]:
    """Who gets a full brief first among non-open users: holds need the explanation most."""
    return sorted(jobs, key=lambda j: (j.gate is not None, j.user))


def full_upper_bound(heap: list, rest: List[Job]) -> int:
    room = sum(max(0, FINAL_DEADLINE_MS - free_at) for free_at, _ in heap)
    room -= FAIL_MS * sum(j.fail_first for j in rest) + BASIC_MS * len(rest)
    return max(0, min(len(rest), room // (FULL_MS - BASIC_MS)))


def plan_rest(heap: list, rest: List[Job], max_full: Optional[int]) -> Tuple[list, Dict[str, int], int]:
    """Largest number of full briefs (<= bound) whose simulated plan ends by the deadline."""
    ranked = rest_order(rest)
    full = full_upper_bound(heap, rest) if max_full is None else min(max_full, len(rest))
    while full >= 0:
        plan = [(job, 'full' if i < full else 'basic') for i, job in enumerate(ranked)]
        rows, _, ends = run_group(heap, plan)
        if max(ends.values(), default=0) <= FINAL_DEADLINE_MS:
            return rows, ends, full
        full -= 1
    raise ValueError('cannot reach everyone by %d ms even with basic briefs' % FINAL_DEADLINE_MS)


def schedule(folder: Path, workers: int = 24, max_rest_full: Optional[int] = None) -> dict:
    """Simulate the whole rush. max_rest_full=0 gives the baseline (only open users get full)."""
    if workers < 1:
        raise ValueError('need at least one worker')
    jobs, opens = load(folder)
    open_jobs = sorted((jobs[u] for u in opens), key=lambda j: j.user)
    rest = [j for u, j in jobs.items() if u not in opens]
    open_rows, heap, open_ends = run_group([(0, w) for w in range(workers)], [(j, 'full') for j in open_jobs])
    missed = [u for u, end in open_ends.items() if end > OPEN_DEADLINE_MS]
    if missed:
        warn('%d open users miss the %d ms full target (e.g. %s): not enough workers; writing the best schedule anyway'
             % (len(missed), OPEN_DEADLINE_MS, missed[0]))
    rest_rows, rest_ends, rest_full = plan_rest(heap, rest, max_rest_full)
    rows = sorted(open_rows + rest_rows, key=lambda r: (r['start_ms'], r['worker']))
    return {'rows': rows, 'jobs': jobs, 'opens': opens, 'ends': {**open_ends, **rest_ends},
            'full': len(open_jobs) + rest_full, 'workers': workers}


def solve(folder, workers: int = 24) -> List[dict]:
    """Entry point used by solve.py: one row per attempt."""
    return schedule(Path(folder), workers)['rows']


def baseline(folder, workers: int = 24) -> List[dict]:
    """Baseline: open users full, everyone else basic, same queue."""
    return schedule(Path(folder), workers, max_rest_full=0)['rows']


# ---------- demo: queue, timeline and one brief ----------

def brief(job: Job, mode: str) -> str:
    """The message one person gets. Full adds an explanation built from job data only."""
    if mode == 'basic':
        return 'Route %s: %s' % (job.route, 'gate %d' % job.gate if job.gate is not None else 'hold')
    if job.gate is None:
        return ('Route %s: hold. %s Dispatch has not cleared a gate for this route yet, '
                'so there is no gate to give you.' % (job.route, HOLD_TEXT))
    return ('Route %s: board at gate %d. Dispatch has cleared this gate for your route; '
            'this is the gate on record for this morning.' % (job.route, job.gate))


def timeline(result: dict, bucket_ms: int = 30_000) -> List[str]:
    """Deliveries finished per time bucket, split by mode, as a text bar chart."""
    modes = {r['user']: r['mode'] for r in result['rows']}  # rows are in start order: last = delivery
    counts: Counter = Counter()
    for user, end in result['ends'].items():
        counts[(end - 1) // bucket_ms, modes[user]] += 1
    lines = []
    for b in range(FINAL_DEADLINE_MS // bucket_ms):
        full, basic = counts[b, 'full'], counts[b, 'basic']
        bar = '#' * (full // 20) + '.' * (basic // 20)
        lines.append('%3d-%3ds  full %5d  basic %5d  %s' % (b * bucket_ms // 1000, (b + 1) * bucket_ms // 1000, full, basic, bar))
    return lines


def queue_summary(result: dict) -> List[str]:
    jobs, rows = result['jobs'], result['rows']
    ends = sorted(result['ends'].values())
    p95 = ends[-(-95 * len(ends) // 100) - 1]
    fails = sum(j.fail_first for j in jobs.values())
    return ['%d people | %d opened the app | %d fail first (retry after %d ms) | %d workers'
            % (len(jobs), len(result['opens']), fails, BACKOFF_MS, result['workers']),
            '%d attempts | %d full (%.1f%%) | %d basic | p95 %d ms | last %d ms'
            % (len(rows), result['full'], 100 * result['full'] / len(jobs), len(jobs) - result['full'], p95, ends[-1])]


def describe(folder, user: Optional[str] = None, workers: int = 24) -> str:
    """Short text for the demo: the queue, a timeline and the brief for one user."""
    result = schedule(Path(folder), workers)
    lines = queue_summary(result) + [''] + timeline(result) + ['']
    if user is None:
        return '\n'.join(lines)
    job = result['jobs'].get(user)
    if job is None:
        return '\n'.join(lines + ['No job for user %s.' % user])
    tag = 'opened the app' if user in result['opens'] else 'scheduled only'
    lines.append('%s (%s, route %s):' % (user, tag, job.route))
    attempts = [r for r in result['rows'] if r['user'] == user]
    for i, r in enumerate(attempts):
        failed = job.fail_first and i == 0
        length = FAIL_MS if failed else DURATION[r['mode']]
        outcome = 'failed, nothing sent' if failed else r['mode'] + ' sent'
        lines.append('  worker %2d  %6d-%6d ms  %s' % (r['worker'], r['start_ms'], r['start_ms'] + length, outcome))
    lines.append('  Brief: ' + brief(job, attempts[-1]['mode']))
    return '\n'.join(lines)


def main() -> None:
    cli = argparse.ArgumentParser(description='Queue, timeline and one brief for the 9:00 rush.')
    cli.add_argument('folder', type=Path)
    cli.add_argument('--user', help='show the attempts and brief for this user')
    cli.add_argument('--workers', type=int, default=24)
    cli.add_argument('--baseline', action='store_true', help='print baseline attempt rows as JSON Lines')
    args = cli.parse_args()
    try:
        if args.baseline:
            for row in baseline(args.folder, args.workers):
                print(json.dumps(row))
        else:
            print(describe(args.folder, args.user, args.workers))
    except (ValueError, OSError) as error:
        sys.exit('rush: %s' % error)


if __name__ == '__main__':
    main()
