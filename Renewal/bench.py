"""Measures the renewal entry against a naive baseline. Standard library only, Python 3.9+.

    python3 bench.py                              # 1000 and 10000 people, 3 runs each
    python3 bench.py --sizes 1000 --runs 5

Each run is a fresh subprocess, so peak memory is per run. A run loads every input file,
answers every question and writes the answers file (this is "Total seconds"). It then adds
ONE new record to one room and times re-answering ALL questions ("Time after one update").
check.py grades each approach's answers file. The table is printed and written to BENCHMARK.md.
"""
import argparse
import json
import platform
import re
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
APPROACHES = ('Baseline', 'Entry')
UPDATE_ID = 'bench-update-0001'  # invented id for the one live record added after the run


# ---------------------------------------------------------------- child process (one run)

def peak_mib():
    """Peak resident memory of this process. ru_maxrss is bytes on macOS, KiB on Linux."""
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == 'darwin' else peak / 1024


def build_chief(approach, tables):
    from chief.baseline import BaselineChief, ScanStore
    from chief.engine import Chief
    from chief.store import Store
    if approach == 'Baseline':
        return BaselineChief(ScanStore.from_tables(tables))
    return Chief(Store.from_tables(tables))


def answer_all(chief, questions):
    """Same loop as starter.py: a failing question is answered with nulls, never dropped."""
    from chief.engine import EMPTY
    lines = []
    for q in questions:
        try:
            result = chief.answer(q)
        except Exception as error:
            print('WARNING question %s: %s' % (q.get('id'), error), file=sys.stderr)
            result = dict(EMPTY)
        lines.append(json.dumps(dict(result, q=q['id']), allow_nan=False))
    return lines


def pick_update(chief, questions):
    """A copy of a delivered mail (else any record) in the first question's room, with a new id."""
    from chief.store import ROOM_TABLES
    for q in questions:
        task = chief.store.task(q['org'], q['task'])
        if not task:
            continue
        org, room = q['org'], task['room']
        mails = [m for m in chief.store.room(org, room, 'mail') if m.get('delivery') == 'delivered']
        candidates = [('mail', m) for m in mails] + [
            (t, r) for t in ROOM_TABLES for r in chief.store.room(org, room, t)]
        if candidates:
            table, template = candidates[0]
            return table, dict(template, id=UPDATE_ID), (org, room)
    raise SystemExit('No question has a task with room records; cannot test an update')


def room_records(chief, org, room):
    from chief.store import ROOM_TABLES
    return sum(len(chief.store.room(org, room, t)) for t in ROOM_TABLES)


def measure_update(approach, chief, questions):
    table, row, (org, room) = pick_update(chief, questions)
    if not chief.store.add(table, row):
        raise SystemExit('Update record was ignored as a duplicate')
    before = chief.computed
    start = time.perf_counter()
    answer_all(chief, questions)
    seconds = time.perf_counter() - start
    if approach == 'Baseline':
        reread = chief.store.total_room_records() * (chief.computed - before)
    else:
        reread = room_records(chief, org, room)
    return {'update_ms': seconds * 1000, 'recomputed': chief.computed - before,
            'questions': len(questions), 'update_table': table, 'room_records': room_records(chief, org, room),
            'records_scanned': reread}


def run_child(approach, folder, out_path):
    """The full pipeline, timed from before the solution's own imports to the closed output file."""
    start = time.perf_counter()
    sys.path.insert(0, str(HERE))
    import starter
    tables = {name: list(starter.read(folder, name)) for name in starter.TABLES}
    chief = build_chief(approach, tables)
    questions = list(starter.read(folder, 'questions'))
    with open(out_path, 'w', encoding='utf-8') as out:
        out.write('\n'.join(answer_all(chief, questions)) + '\n')
    total = time.perf_counter() - start
    memory = peak_mib()
    computed = chief.computed
    result = dict(measure_update(approach, chief, questions), total_s=total, peak_mib=memory,
                  first_pass_computed=computed)
    print(json.dumps(result))


# ---------------------------------------------------------------- parent process (the report)

def spawn(approach, folder, out_path):
    cmd = [sys.executable, str(Path(__file__).resolve()), '--child', approach, str(folder), str(out_path)]
    done = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    if done.returncode != 0:
        raise SystemExit('%s run failed on %s:\n%s' % (approach, folder, done.stderr))
    return json.loads(done.stdout.strip().splitlines()[-1])


def grade(size, out_path):
    """Runs the kit's check.py and returns (points text, groups text)."""
    cmd = [sys.executable, str(HERE / 'check.py'), 'renewal', str(size), str(out_path)]
    done = subprocess.run(cmd, capture_output=True, text=True, cwd=str(HERE))
    found = re.search(r'Correct groups (\d+/\d+) \| ([\d.]+)/20', done.stdout)
    if not found:
        raise SystemExit('check.py gave no score for %s:\n%s%s' % (out_path, done.stdout, done.stderr))
    return found.group(2), found.group(1)


def median_of(samples, key):
    return statistics.median(sample[key] for sample in samples)


def measure(size, approach, runs, workdir):
    folder = HERE / 'data' / str(size) / 'renewal'
    out_path = Path(workdir) / ('%s-%s.jsonl' % (size, approach.lower()))
    samples = [spawn(approach, folder, out_path) for _ in range(runs)]
    points, groups = grade(size, out_path)
    last = samples[-1]
    return {'size': size, 'approach': approach, 'total_s': median_of(samples, 'total_s'),
            'peak_mib': median_of(samples, 'peak_mib'), 'update_ms': median_of(samples, 'update_ms'), 'recomputed': last['recomputed'], 'questions': last['questions'],
            'room_records': last['room_records'], 'update_table': last['update_table'],
            'points': points, 'groups': groups, 'output': out_path}


def machine():
    if sys.platform == 'darwin':
        try:
            cpu = subprocess.run(['sysctl', '-n', 'machdep.cpu.brand_string'], capture_output=True,
                                 text=True, check=True).stdout.strip()
            return '%s, macOS %s' % (cpu, platform.mac_ver()[0])
        except (OSError, subprocess.CalledProcessError):
            pass
    return '%s, %s' % (platform.processor() or platform.machine(), platform.platform())


def table(rows):
    lines = ['| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |',
             '| ---: | --- | ---: | ---: | ---: | ---: |']
    for r in rows:
        update = '%.1f ms (%d of %d questions recomputed)' % (r['update_ms'], r['recomputed'], r['questions'])
        lines.append('| {:,} | {} | {:.3f} | {:.1f} | {} | {}/20 |'.format(
            r['size'], r['approach'], r['total_s'], r['peak_mib'], update, r['points']))
    return lines


def notes(rows, runs):
    same = {}
    for r in rows:
        same.setdefault(r['size'], []).append(r['output'].read_bytes())
    identical = all(len(set(outputs)) == 1 for outputs in same.values())
    entry = [r for r in rows if r['approach'] == 'Entry']
    reread = '; '.join('{:,} people: {} records in that room ({} table +1)'.format(
        r['size'], r['room_records'], r['update_table']) for r in entry)
    return [
        '',
        '## How measured',
        '',
        '- Machine: %s. Python %s (`%s`).' % (machine(), platform.python_version(), sys.executable),
        '- Command: `python3 bench.py --sizes %s --runs %d`. Each number is the **median of %d run(s)**; '
        'every run is a fresh subprocess.' % (' '.join(str(r['size']) for r in entry), runs, runs),
        '- Questions: the kit\'s `data/<people>/renewal/questions.jsonl`, the same for both approaches.',
        '- **Total seconds**: wall time (`time.perf_counter`) inside the run, from before the solution\'s '
        'imports, through reading all input files, indexing, answering every question, to writing and '
        'closing the answers file. Python interpreter start-up (about 20 ms) is not included.',
        '- **Peak memory**: `resource.getrusage(RUSAGE_SELF).ru_maxrss` read in the run\'s own process right '
        'after the answers file is written (bytes on macOS, KiB on Linux, shown in MiB). It is the whole '
        'process, interpreter included.',
        '- **Time after one update**: after the full run, ONE new record (a copy of a delivered mail with the '
        'invented id `%s`) is added to the room of the first question through `Store.add`, then ALL '
        'questions are answered again and timed. The count is `Chief.computed` (answers actually '
        'computed).' % UPDATE_ID,
        '- **Checker points**: the kit\'s `check.py renewal <people> <answers file>` on each approach\'s '
        'answers file.',
        '- **Baseline** (`chief/baseline.py`): the same decision modules, but no room index (every lookup '
        'scans the full table and filters by org and room) and no answer cache (every question is '
        'recomputed every time). **Entry**: `chief/store.py` indexes records by (org, room) once; '
        '`chief/engine.py` caches answers by room version.',
        '- Baseline and Entry answers files are %s.' % (
            'byte-identical at every size' if identical else 'NOT identical (investigate)'),
        '',
        '## Which records are read again after a change',
        '',
        'Entry: only the touched room. `Store.add` bumps that room\'s version, so only questions about '
        'that room miss the cache and re-read that room\'s records; every other answer comes from the cache. '
        'Measured: %s. Baseline: every question is recomputed and every lookup rescans the full tables.' % reread,
        '',
        'Not measured: CPU time, interpreter start-up, and memory of the separate check.py process.',
    ]


def report(rows, runs):
    text = '\n'.join(['# Benchmark: renewal entry vs naive baseline', ''] + table(rows) + notes(rows, runs))
    print(text)
    if sorted({row['size'] for row in rows}) != [1000, 10000]:
        print('\nPartial run (not both sizes): printed only; the committed BENCHMARK.md was left unchanged.')
        return
    (HERE / 'BENCHMARK.md').write_text(text + '\n', encoding='utf-8')
    print('\nWrote %s' % (HERE / 'BENCHMARK.md'))


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument('--sizes', nargs='+', type=int, default=[1000, 10000], choices=[1000, 10000])
    cli.add_argument('--runs', type=int, default=3, help='runs per size and approach; the median is reported')
    cli.add_argument('--child', nargs=3, metavar=('APPROACH', 'FOLDER', 'OUT'), help=argparse.SUPPRESS)
    args = cli.parse_args()
    if args.child:
        approach, folder, out_path = args.child
        return run_child(approach, Path(folder), Path(out_path))
    if args.runs < 1:
        cli.error('--runs must be at least 1')
    with tempfile.TemporaryDirectory(prefix='renewal-bench-') as workdir:
        rows = [measure(size, approach, args.runs, workdir) for size in args.sizes for approach in APPROACHES]
        report(rows, args.runs)


if __name__ == '__main__':
    main()
