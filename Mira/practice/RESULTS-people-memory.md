# Practice tracks 01 (people) and 02 (memory): results

**Machine:** Apple M6 Mac, 32 GB RAM, macOS (Darwin 27.2.0, arm64). **Python:** 3.15.2 for the measurements. The solvers and checker also pass on Python 3.9.6 (`/Library/Developer/CommandLineTools/usr/bin/python3`), with byte-identical output. Standard library only. No model calls, no network, nothing is sent.

**Reproduce:** `python3 measure_people_memory.py` (about 70 s; most of it is the memory baseline at 10,000).

## Checker

| Track | Size | Result |
| --- | ---: | --- |
| people | 1000 | 100 of 100 correct, PASS |
| people | 10000 | 1000 of 1000 correct, PASS |
| memory | 1000 | 1080 of 1080 correct, PASS |
| memory | 10000 | 10800 of 10800 correct, PASS |

## How it was measured

- **Baseline** (`solve_baseline` in each module) scans every record for every query. **Indexed** (`solve`) groups records once by (org, route), so a lookup reads only its own route's records. The two give identical answers (the script compares a hash of each output).
- Each approach and size runs in its own child process, so peak memory is not shared.
- **Total run**: one cold, complete solve (read files, index, answer every query).
- **Load + index**: reading and indexing the records again for the warm store.
- **Warm p95 lookup**: each request timed separately after loading, five passes, all samples sorted, value at position ceil(0.95 × count) counting from one.
- **Peak memory**: `resource.getrusage(...).ru_maxrss` of the child (bytes on macOS, converted to MiB). This covers the whole child, including the Python interpreter (about 24 MiB on its own), the cold run and the warm store.
- **Memory cache**: keyed by (org, route, viewer, plan time). Every hit is rechecked against `forgot_at`/`revoked_at` at the new request time. If any cached source is now suppressed, the entry is dropped and the answer recomputed. The cache is emptied at the start of each warm pass, so every pass replays the real `at`-ordered stream.

## people (track 01)

### 1,000 members (100 queries)

| Approach | Load + index | Total run | Peak memory | Warm p95 lookup | Rows inspected per lookup |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.7 ms | 6.7 ms | 24.5 MiB | 64.4 µs | 1,060 |
| indexed | 0.8 ms | 1.5 ms | 24.5 MiB | 7.0 µs | 52 |

### 10,000 members (1,000 queries)

| Approach | Load + index | Total run | Peak memory | Warm p95 lookup | Rows inspected per lookup |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 6.7 ms | 588.2 ms | 35.0 MiB | 669.8 µs | 10,600 |
| indexed | 8.0 ms | 16.7 ms | 34.9 MiB | 7.7 µs | 52 |

Directory counts (TW, 1,000): 1,000 members, 980 active, 20 deactivated, 20 invites (plus 20 orphans, which are not members).

## memory (track 02)

### 1,000 members (1,080 queries)

| Approach | Load + index | Total run | Peak memory | Warm p95 lookup | Facts inspected per lookup |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 0.9 ms | 107.3 ms | 26.8 MiB | 109.0 µs | 1,060 |
| indexed | 0.9 ms | 10.0 ms | 27.0 MiB | 8.2 µs | 51 |

Answer cache per pass: 0 hits, 1,060 misses, 20 entries dropped on recheck because a source had become suppressed.

### 10,000 members (10,800 queries)

| Approach | Load + index | Total run | Peak memory | Warm p95 lookup | Facts inspected per lookup |
| --- | ---: | ---: | ---: | ---: | ---: |
| baseline | 8.7 ms | 10,347.1 ms | 57.9 MiB | 1,023.8 µs | 10,600 |
| indexed | 9.4 ms | 114.0 ms | 60.0 MiB | 11.6 µs | 51 |

Answer cache per pass: 0 hits, 10,600 misses, 200 entries dropped on recheck.

## Trade-off and what the numbers say

- The index costs about the same to build as the baseline's plain list, and a little more memory (about 2 MiB at 10,000 facts). Lookups read about 52 records instead of 10,600, so warm p95 stays near 8–12 µs at both sizes while the baseline grows about 10× with the data.
- The cache is honest rather than helpful on this data. The only repeated keys are historical questions asked after a forget (Mira's 08:58 "what did the plan say at 08:43?"). Every one of those is caught by the recheck and recomputed, so there are no plain hits. The point is safety: a cached answer can never bring back a forgotten note.
- If inputs doubled overnight: per-lookup work stays flat (one route's records); only load time and memory grow linearly. The next step would be a second-level index by (org, route, normalised name) for people, and by (org, route, field) for memory.
