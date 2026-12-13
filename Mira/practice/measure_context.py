"""Measure track 03 (context): naive full-scan baseline vs the (org, route, day) index.

    python3 measure_context.py            # both sizes, both approaches, prints a Markdown table

Each (approach, size) runs in its own child process so peak memory (ru_maxrss) is not
shared between runs. Per child:
- load:  read blocks + queries (baseline keeps a flat list; indexed builds the index)
- total: load + one cold pass answering every query
- p95:   warm per-request time; each request timed separately, five passes, sorted,
         value at position ceil(0.95 x count) counting from one (README rule)
- rss:   resource.getrusage(RUSAGE_SELF).ru_maxrss (bytes on macOS, KiB on Linux)
Both approaches must produce identical rows; the child reports a digest to prove it.
Python 3.9+, standard library only.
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
import context  # noqa: E402

SIZES = ('1000', '10000')
APPROACHES = ('baseline', 'indexed')
WARM_PASSES = 5


def load(approach: str, folder: Path):
    blocks = context.read_jsonl(folder / 'blocks.jsonl')
    queries = list(context.read_jsonl(folder / 'context_queries.jsonl'))
    if approach == 'indexed':
        index = context.build_index(blocks)
        return queries, lambda q: context.answer(q, index.get(context.scope_key(q), []))
    flat = list(blocks)
    return queries, lambda q: context.answer(q, context.scan_visible(flat, q))


def p95(samples: list) -> float:
    ordered = sorted(samples)
    return ordered[math.ceil(0.95 * len(ordered)) - 1]


def child(approach: str, size: str) -> dict:
    start = time.perf_counter()
    queries, lookup = load(approach, HERE / 'data' / size)
    loaded = time.perf_counter()
    rows = [lookup(q) for q in queries]
    finished = time.perf_counter()
    samples = []
    for _ in range(WARM_PASSES):
        for query in queries:
            t0 = time.perf_counter_ns()
            lookup(query)
            samples.append(time.perf_counter_ns() - t0)
    digest = hashlib.sha256(json.dumps(rows, sort_keys=True).encode()).hexdigest()[:12]
    return {'approach': approach, 'size': size, 'queries': len(queries),
            'load_ms': (loaded - start) * 1e3, 'total_ms': (finished - start) * 1e3,
            'p95_us': p95(samples) / 1e3, 'samples': len(samples),
            'rss_bytes': peak_rss_bytes(), 'digest': digest}


def peak_rss_bytes() -> int:
    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return raw if sys.platform == 'darwin' else raw * 1024


def run_child(approach: str, size: str) -> dict:
    out = subprocess.run([sys.executable, __file__, '--child', approach, size],
                         check=True, capture_output=True, text=True)
    return json.loads(out.stdout)


def table(results: list) -> str:
    lines = ['| Size | Approach | Queries | Load/index (ms) | Total run (ms) | Peak RSS (MiB) '
             '| Warm p95 lookup (µs) | p95 samples | Output digest |',
             '|---|---|---:|---:|---:|---:|---:|---:|---|']
    for r in results:
        lines.append('| %s | %s | %d | %.1f | %.1f | %.1f | %.1f | %d | %s |' % (
            r['size'], r['approach'], r['queries'], r['load_ms'], r['total_ms'],
            r['rss_bytes'] / 2 ** 20, r['p95_us'], r['samples'], r['digest']))
    return '\n'.join(lines)


def main() -> None:
    if len(sys.argv) == 4 and sys.argv[1] == '--child':
        print(json.dumps(child(sys.argv[2], sys.argv[3])))
        return
    results = [run_child(a, s) for s in SIZES for a in APPROACHES]
    for size in SIZES:
        digests = {r['digest'] for r in results if r['size'] == size}
        if len(digests) != 1:
            sys.exit('Baseline and indexed answers differ at size %s' % size)
    print('Machine: %s, %s; Python %s' % (platform.machine(), platform.platform(), platform.python_version()))
    print(table(results))


if __name__ == '__main__':
    main()
