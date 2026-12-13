# Benchmark: shuttle entry vs naive baseline

| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline | 3.325 | 44.0 | 3285.1 ms (1113 of 1113 questions recomputed) | 20.00/20 |
| 1,000 | Entry | 0.052 | 46.6 | 3.9 ms (50 of 1113 questions recomputed) | 20.00/20 |
| 10,000 | Baseline (1 run) | 368.132 | 219.8 | 362.3 s (11125 of 11125 questions recomputed) | 20.00/20 |
| 10,000 | Entry | 0.627 | 250.3 | 35.2 ms (54 of 11125 questions recomputed) | 20.00/20 |

## How measured

- Machine: Apple M6, macOS 27.2.1. Python 3.15.2.
- Command: `python3 bench.py --sizes 1000 10000 --runs 3`. Each number is the **median of 3 runs**; every run is a fresh subprocess. Run once because one run took over 60 s: 10,000 people Baseline.
- Questions: the kit's `data/<people>/shuttle/questions.jsonl`, the same for both approaches.
- **Total seconds**: wall time (`time.perf_counter`) inside the run, from before the solution's imports, through reading all input files, indexing, answering every question, to writing and closing the answers file. Python interpreter start-up is not included.
- **Peak memory**: `resource.getrusage(RUSAGE_SELF).ru_maxrss` read in the run's own process right after the answers file is written (bytes on macOS, KiB on Linux, shown in MiB). It is the whole process, interpreter included.
- **Time after one update**: after the full run, ONE new record is added through `Store.add`: a copy of the approved transport sheet used by the first question that has a gate decision, with revision +1 and the invented id `bench-update-0001`. Then ALL questions are answered again and timed. The count is `Chief.computed` (answers actually computed).
- **Checker points**: the kit's `check.py shuttle <people> <answers file>` on each approach's answers file.
- **Baseline** (`chief/baseline.py`): the same decision modules and the same `Chief._compute`, but no index (every lookup scans the full table and filters by organisation and address, staff or trip) and no answer cache (every question is recomputed every time). **Entry**: `chief/store.py` indexes records by (org, address), (org, staff) and (org, trip) once; `chief/engine.py` caches each answer with the versions of the index keys it read.
- Baseline and Entry answers files are byte-identical at every size.

## Which records are read again after a change

Entry: only answers that read the changed key. `Store.add` bumps the version of the trip key (org, trip) the new sheet belongs to, so only questions whose cached answer read that trip miss the cache and re-read that trip's dispatch records (plus their own login, addresses and mail, through the index); every other answer comes from the cache. A replayed duplicate bumps no version and recomputes nothing. Measured: 1,000 people: 50 of 1,113 questions recomputed, each reading that trip's 9 dispatch records (the new one included); 10,000 people: 54 of 11,125 questions recomputed, each reading that trip's 8 dispatch records (the new one included). Baseline: every question is recomputed and every lookup rescans the full tables.

Not measured: CPU time, interpreter start-up, and memory of the separate check.py process.

Cost of answering after an update: ₹0 (no model or paid service is called).
