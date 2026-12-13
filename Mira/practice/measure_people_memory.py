"""Measure baseline vs indexed for tracks 01 (people) and 02 (memory). Standard library only.

    python3 measure_people_memory.py            # all tracks, sizes and approaches; prints Markdown

Each (track, size, approach) runs in its own child process so peak memory is not shared.
In each child:
  * total run time  = one cold, complete solve (read files, index, answer every query);
  * load / index    = time to read and index the records again (the warm store used below);
  * warm p95        = every request timed separately after loading, five passes, all samples
                      sorted, value at position ceil(0.95 x count) counting from one;
  * peak memory     = resource.getrusage ru_maxrss of the child (bytes on macOS, KiB on Linux).
For memory/indexed the answer cache is emptied at the start of each pass, so every pass replays
the real `at`-ordered stream (hits and rechecks included) instead of serving pass 1's answers.
Both approaches must produce identical answers; the parent checks a hash of each output.
"""
import hashlib
import json
import math
import platform
import resource
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import memory  # noqa: E402
import people  # noqa: E402

PASSES = 5
SIZES = ('1000', '10000')
TRACKS = ('people', 'memory')
APPROACHES = ('baseline', 'indexed')


def answers_digest(rows: list) -> str:
    normalised = sorted(json.dumps(dict(r, sources=sorted(r['sources'])) if 'sources' in r else r,
                                   sort_keys=True) for r in rows)
    return hashlib.sha256('\n'.join(normalised).encode()).hexdigest()


def peak_memory_mib() -> float:
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 * 1024) if sys.platform == 'darwin' else peak / 1024


def build(track: str, approach: str, folder: Path):
    """Return (solve function, store class with .load(folder), queries)."""
    module = people if track == 'people' else memory
    solve = module.solve if approach == 'indexed' else module.solve_baseline
    store_class = {('people', 'indexed'): people.Directory, ('people', 'baseline'): people.BaselineDirectory,
                   ('memory', 'indexed'): memory.MemoryStore, ('memory', 'baseline'): memory.BaselineMemory}
    return solve, store_class[(track, approach)], module.load_queries(folder)


def inspected_per_lookup(store, queries: list) -> float:
    """Mean candidate records a single lookup looks at."""
    if hasattr(store, 'candidate_rows'):
        return sum(len(store.candidate_rows(q)) for q in queries) / len(queries)
    if hasattr(store, 'candidate_facts'):
        return sum(len(store.candidate_facts(q)) for q in queries) / len(queries)
    return float(len(getattr(store, 'rows', getattr(store, 'facts', []))))


def warm_samples(store, queries: list) -> list:
    answer_one = store.answer if hasattr(store, 'answer') else store.lookup
    samples = []
    for _ in range(PASSES):
        if hasattr(store, 'reset_cache'):
            store.reset_cache()
        for query in queries:
            started = time.perf_counter_ns()
            answer_one(query)
            samples.append(time.perf_counter_ns() - started)
    return sorted(samples)


def measure_one(track: str, size: str, approach: str) -> dict:
    folder = HERE / 'data' / size
    solve, store_class, queries = build(track, approach, folder)
    started = time.perf_counter()
    rows = list(solve(folder))
    total_s = time.perf_counter() - started
    started = time.perf_counter()
    store = store_class.load(folder)
    load_s = time.perf_counter() - started
    samples = warm_samples(store, queries)
    result = {'track': track, 'size': size, 'approach': approach, 'queries': len(queries),
              'load_ms': load_s * 1000, 'total_ms': total_s * 1000,
              'p95_us': samples[math.ceil(0.95 * len(samples)) - 1] / 1000, 'samples': len(samples),
              'inspected': inspected_per_lookup(store, queries), 'digest': answers_digest(rows)}
    if hasattr(store, 'stats'):
        result['cache'] = dict(store.stats)
    result['peak_mib'] = peak_memory_mib()
    return result


def run_child(track: str, size: str, approach: str) -> dict:
    output = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--one', track, size, approach],
                            check=True, capture_output=True, text=True).stdout
    return json.loads(output)


def markdown(results: list) -> str:
    lines = []
    for track in TRACKS:
        for size in SIZES:
            rows = [r for r in results if r['track'] == track and r['size'] == size]
            same = len({r['digest'] for r in rows}) == 1
            lines += ['', '### %s, %s members (%d queries, answers identical: %s)'
                      % (track, size, rows[0]['queries'], 'yes' if same else 'NO'), '',
                      '| Approach | Load + index | Total run | Peak memory | Warm p95 lookup | Records inspected per lookup |',
                      '| --- | ---: | ---: | ---: | ---: | ---: |']
            for r in rows:
                lines.append('| %s | %.1f ms | %.1f ms | %.1f MiB | %.1f µs | %.0f |' % (
                    r['approach'], r['load_ms'], r['total_ms'], r['peak_mib'], r['p95_us'], r['inspected']))
            cache = [r['cache'] for r in rows if 'cache' in r]
            if cache:
                lines.append('')
                lines.append('Answer cache, last pass: %(hits)d hits (each rechecked), %(misses)d misses, '
                             '%(invalidated)d entries dropped because a source became suppressed.' % cache[0])
    return '\n'.join(lines)


def main() -> None:
    if len(sys.argv) == 5 and sys.argv[1] == '--one':
        print(json.dumps(measure_one(*sys.argv[2:5])))
        return
    results = [run_child(t, s, a) for t in TRACKS for s in SIZES for a in APPROACHES]
    print('Machine: %s %s, %s; Python %s; %d warm passes per approach.'
          % (platform.system(), platform.release(), platform.machine(), platform.python_version(), PASSES))
    print(markdown(results))


if __name__ == '__main__':
    main()
