# Track 03 · context / Can I print the sign? — results

Code: `context.py` (solver), `measure_context.py` (measurements). Python standard library only.
No model calls, no network, no caching between runs, nothing sent to a printer.

## Checker

```
python3 solve.py context data/1000 > out/context-1000.jsonl && python3 check.py context 1000 out/context-1000.jsonl
20 of 20 correct | 0 mismatched | 0 missing
16 guide topics added | 541.6 mean units per query
PASS

python3 solve.py context data/10000 > out/context-10000.jsonl && python3 check.py context 10000 out/context-10000.jsonl
200 of 200 correct | 0 mismatched | 0 missing
135 guide topics added | 520.5 mean units per query
PASS
```

Same output byte for byte on Python 3.9.6 (`/Library/Developer/CommandLineTools/usr/bin/python3`).

Decisions: 1000 = 9 print / 11 hold; 10000 = 81 print / 119 hold. Every print packs 1 or 2 guide topics;
that is the maximum that fits: per query the packer keeps the cheapest approved guide per topic for the
printed gate and takes topics cheapest first, which is optimal for "most distinct topics within budget"
(any k topics cost at least the sum of the k smallest per-topic minimums).

## Approach

- Baseline: keep every block in a list; for each query rescan all blocks for readable + same org/route/day.
- Indexed: one pass groups readable blocks by `(org, route, day)`; unreadable blocks never enter the index.
  Each query is a dict lookup plus work over its own ~50 blocks.
- Both feed the same `answer()` function, and `measure_context.py` refuses to report unless both
  approaches produce identical rows (digest column).

## Measurements

Machine: Apple M6, 32 GB, macOS 27.2.1 (arm64). Each (size, approach) runs in a fresh child process.
Load/index = read blocks and queries (+ build index). Total run = load + one cold pass over all queries.
Peak RSS = `resource.getrusage(RUSAGE_SELF).ru_maxrss` (bytes on macOS, shown in MiB; includes the interpreter).
Warm p95 = each request timed separately after loading, five passes, sorted, value at position
ceil(0.95 × count) counting from one.

Python 3.15.2:

| Size | Approach | Queries | Load/index (ms) | Total run (ms) | Peak RSS (MiB) | Warm p95 lookup (µs) | p95 samples |
|---|---|---:|---:|---:|---:|---:|---:|
| 1000 | baseline | 20 | 1.1 | 2.3 | 24.5 | 62.0 | 100 |
| 1000 | indexed | 20 | 1.1 | 1.2 | 24.4 | 3.8 | 100 |
| 10000 | baseline | 200 | 11.5 | 128.8 | 38.5 | 600.3 | 1000 |
| 10000 | indexed | 200 | 13.2 | 14.4 | 38.3 | 4.8 | 1000 |

Python 3.9.6 (same machine, same inputs):

| Size | Approach | Queries | Load/index (ms) | Total run (ms) | Peak RSS (MiB) | Warm p95 lookup (µs) | p95 samples |
|---|---|---:|---:|---:|---:|---:|---:|
| 1000 | baseline | 20 | 1.5 | 3.3 | 15.7 | 91.4 | 100 |
| 1000 | indexed | 20 | 1.6 | 1.7 | 15.8 | 5.5 | 100 |
| 10000 | baseline | 200 | 15.7 | 219.5 | 34.9 | 1170.6 | 1000 |
| 10000 | indexed | 200 | 16.3 | 18.1 | 34.5 | 6.2 | 1000 |

Reading it: the baseline's per-request time grows with the number of blocks (~10x from 1000 to 10000),
while the indexed lookup stays flat (~4–6 µs). At 10000 the indexed total run is about 9x faster.
Indexing costs about the same as loading the list, and memory is nearly equal because both keep all
readable block dicts in memory; the index holds references, not copies. A second run on 3.15 varied by
a few percent (e.g. 10000 baseline p95 684 µs, indexed 4.3 µs).
