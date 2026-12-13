# Benchmark: renewal entry vs naive baseline

| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline | 0.017 | 28.7 | 10.0 ms (121 of 121 questions recomputed) | 20.00/20 |
| 1,000 | Entry | 0.013 | 28.8 | 0.6 ms (6 of 121 questions recomputed) | 20.00/20 |
| 10,000 | Baseline | 0.450 | 62.5 | 418.7 ms (1201 of 1201 questions recomputed) | 20.00/20 |
| 10,000 | Entry | 0.099 | 64.2 | 2.9 ms (6 of 1201 questions recomputed) | 20.00/20 |

## How measured

- Machine: Apple M6, macOS 27.2.1. Python 3.15.2 (`/Users/lakshman/.local/bin/python3`).
- Command: `python3 bench.py --sizes 1000 10000 --runs 5`. Each number is the **median of 5 run(s)**; every run is a fresh subprocess.
- Questions: the kit's `data/<people>/renewal/questions.jsonl`, the same for both approaches.
- **Total seconds**: wall time (`time.perf_counter`) inside the run, from before the solution's imports, through reading all input files, indexing, answering every question, to writing and closing the answers file. Python interpreter start-up (about 20 ms) is not included.
- **Peak memory**: `resource.getrusage(RUSAGE_SELF).ru_maxrss` read in the run's own process right after the answers file is written (bytes on macOS, KiB on Linux, shown in MiB). It is the whole process, interpreter included.
- **Time after one update**: after the full run, ONE new record (a copy of a delivered mail with the invented id `bench-update-0001`) is added to the room of the first question through `Store.add`, then ALL questions are answered again and timed. The count is `Chief.computed` (answers actually computed).
- **Checker points**: the kit's `check.py renewal <people> <answers file>` on each approach's answers file.
- **Baseline** (`chief/baseline.py`): the same decision modules, but no room index (every lookup scans the full table and filters by org and room) and no answer cache (every question is recomputed every time). **Entry**: `chief/store.py` indexes records by (org, room) once; `chief/engine.py` caches answers by room version.
- Baseline and Entry answers files are byte-identical at every size.

## Which records are read again after a change

Entry: only the touched room. `Store.add` bumps that room's version, so only questions about that room miss the cache and re-read that room's records; every other answer comes from the cache. Measured: 1,000 people: 59 records in that room (mail table +1); 10,000 people: 54 records in that room (mail table +1). Baseline: every question is recomputed and every lookup rescans the full tables.

Not measured: CPU time, interpreter start-up, and memory of the separate check.py process.

Cost of answering after an update: ₹0 (no model or paid service is called). Whole-process cross-check with `/usr/bin/time -l` (includes Python start-up): 0.03 s / 26 MiB at 1,000 people, 0.12 s / 56 MiB at 10,000.
