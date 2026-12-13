# Track 04 rush: results

Code: `rush.py` (entry `solve(folder, workers)`, called by `solve.py`). Python 3.9+, standard library only, no model calls, no real waiting.
Machine: Apple M6, Python 3.15.2 (outputs are byte-identical under Python 3.9.6).

## Commands

```
mkdir -p out
python3 solve.py rush data/1000  > out/rush-1000.jsonl  && python3 check.py rush 1000  out/rush-1000.jsonl
python3 solve.py rush data/10000 > out/rush-10000.jsonl && python3 check.py rush 10000 out/rush-10000.jsonl
python3 solve.py rush data/10000 --workers 20 > out/rush-10000-w20.jsonl && python3 check.py rush 10000 out/rush-10000-w20.jsonl --workers 20
python3 rush.py data/10000 --baseline > out/rush-baseline-10000.jsonl     # baseline rows
python3 rush.py data/1000 --user U00459                                  # queue, timeline, one brief
```

## Checker results (simulated)

| Run | Full share | p95 finish | Last finish | Late | Open missed | Result |
|---|---:|---:|---:|---:|---:|---|
| 1000, 24 workers | 980 / 980 (100.0%) | 48,000 ms | 50,400 ms | 0 | 0 | PASS |
| 10000, 24 workers | 4,791 / 9,800 (48.9%) | 294,850 ms | 300,000 ms | 0 | 0 | PASS |
| 10000, 20 workers (live change) | 3,530 / 9,800 (36.0%) | 293,950 ms | 300,000 ms | 0 | 0 | PASS |
| Baseline 1000, 24 | 196 (20.0%) | 18,400 ms | 18,900 ms | 0 | 0 | PASS |
| Baseline 10000, 24 | 1,960 (20.0%) | 182,900 ms | 188,000 ms | 0 | 0 | PASS |
| Baseline 10000, 20 | 1,960 (20.0%) | 219,350 ms | 225,450 ms | 0 | 0 | PASS |

Baseline = same queue, open users full, everyone else basic. Our plan more than doubles full briefs at 10000 (48.9% vs 20.0%) and at 20 workers (36.0% vs 20.0%).

Capacity bound for full briefs = (workers x 300,000 - 400 x fail_first - 250 x people) / 950: 4,793 at 24 workers, 3,530 at 20 workers. We reach 4,791 (2 short, lost to packing granularity at the 300 s edge) and 3,530 (the bound).

## Real run time and peak memory (5 fresh processes each, `solve()` only, RSS from `resource.getrusage`, bytes on macOS)

| Run | Median | Worst | Peak RSS |
|---|---:|---:|---:|
| solve 1000, 24 | 3 ms | 3 ms | 23.2 MB |
| solve 10000, 24 | 34 ms | 35 ms | 29.9 MB |
| solve 10000, 20 | 25 ms | 26 ms | 28.2 MB |
| baseline 1000, 24 | 2 ms | 3 ms | 22.0 MB |
| baseline 10000, 24 | 25 ms | 25 ms | 28.1 MB |
| baseline 10000, 20 | 25 ms | 25 ms | 28.1 MB |

## Decision log

- **Two phases on one worker heap.** Open users first, all full: their failed first attempts run first so the 2 s back-off overlaps other briefs; retries go at the end of the phase. At 20 workers this is tight (2,391,200 ms of open work in 2,400,000 ms of capacity before 120 s) and still fits: open phase ends at 119,600 ms.
- **How many full for the rest.** Start at the capacity bound, simulate, step down until the last finish is at most 300,000 ms (3 simulations at 24 workers, 1 at 20). Fulls are placed before basics (longest first), so the 250 ms basics fill the gaps at the end.
- **Who gets the spare full briefs.** Hold (null gate) users first, because the explanation matters most when there is no gate to give; ties by user ID only for a stable order.
- **Visible trade-off: full share vs p95.** Packing to the 300 s edge maximises full briefs but pushes p95 to about 295 s. The baseline finishes everyone by 188 s (p95 183 s) but gives only 20% full.
- **One message per person.** Each user is one job; repeated schedule triggers collapse into it. Failed attempts carry `gate: null` and send nothing; exactly one success follows.
- **Bad input** (malformed JSON or job rows) is skipped with a warning on stderr; if open users cannot all get full by 120 s, it prints a warning with the count and still writes the best schedule.

## If inputs doubled overnight

At 20,000 people on 24 workers, open users alone (about 3,920 x 1.2 s) need about 4.7 M ms against 2.88 M ms of capacity before 120 s, so the 120 s target is infeasible; the code says so instead of emitting a bad plan. The fix is more workers (about 40 for the open target) or a shorter full brief. Runtime is O(n log workers), so compute is not the limit.

## Not done

- 24-worker full count is 2 below the capacity bound; an exact per-worker fill at the deadline could recover them.
