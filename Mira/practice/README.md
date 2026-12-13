# The 9:10 shuttle · all four practice tracks

All four tracks are solved. Every one passes the kit's practice checker at both sizes. Python 3.9 or later, standard library only, no network, no model calls. Nothing is sent, printed or notified.

## One command

From this folder, with the kit's `data` folder next to this file:

```sh
python3 solve.py people  data/1000  > out/people-1000.jsonl   && python3 check.py people  1000 out/people-1000.jsonl
python3 solve.py memory  data/1000  > out/memory-1000.jsonl   && python3 check.py memory  1000 out/memory-1000.jsonl
python3 solve.py context data/1000  > out/context-1000.jsonl  && python3 check.py context 1000 out/context-1000.jsonl
python3 solve.py rush    data/1000  > out/rush-1000.jsonl     && python3 check.py rush    1000 out/rush-1000.jsonl
python3 solve.py rush    data/10000 --workers 20 > out/rush-10000-w20.jsonl && python3 check.py rush 10000 out/rush-10000-w20.jsonl --workers 20
```

Use `data/10000` (and `10000` for the checker) for the larger company. Any folder with the same files works.

## Results

| Track | 1,000 members | 10,000 members |
| --- | --- | --- |
| 01 people | 100/100 correct, PASS | 1,000/1,000 correct, PASS |
| 02 memory | 1,080/1,080 correct, PASS | 10,800/10,800 correct, PASS |
| 03 context | 20/20 correct, 16 guide topics, PASS | 200/200 correct, 135 guide topics, PASS |
| 04 rush (24 workers) | 980 delivered, 100% full, last 50.4 s, PASS | 9,800 delivered, 48.9% full, last 300 s, PASS |
| 04 rush (20 workers, live change) | | 9,800 delivered, 36.0% full, 0 late, PASS |

Measurements, baselines and how they were taken are in [RESULTS-people-memory.md](RESULTS-people-memory.md), [RESULTS-context.md](RESULTS-context.md) and [RESULTS-rush.md](RESULTS-rush.md). The headline figures, at 10,000 members:

| Track | Baseline (scan every row) | Ours (indexed by org and route) |
| --- | --- | --- |
| people, warm p95 lookup | 669.8 µs, 10,600 rows read | 7.7 µs, 52 rows read |
| memory, total run | 10.3 s | 0.11 s |
| context, warm p95 lookup | 600.3 µs | 4.8 µs |
| rush, full briefs | 20.0% (open users only) | 48.9% (most that fit before 300 s) |

## Decision log

- **people**: the directory is indexed once by (org, route), so a lookup reads only that route's rows. Names are compared trimmed and case-insensitive. A partial name never matches. When two people match, the answer is `ask`, and the demo shows a distinguishing role taken only from eligible people. Deactivating the matched marshal after a preview turns `match` into `none`.
- **memory**: the query stream is read in time order with two clocks: `as_of` for the plan and `at` for forget and revoke. Every cached answer is checked again at the new request time, and a forgotten source is dropped and recomputed. A suppressed note is never printed, even in a trace; only its ID is named. On this data the cache never serves an answer: every repeat is a question asked after a forget, and the recheck rightly drops it. The cache adds safety here, not speed.
- **context**: unreadable blocks are removed before anything else. Approved Docs and confirmed Board are each ranked on their own. Print only when both exist and agree; otherwise hold, with a null gate. On a print, the cheapest approved guide per topic is added, cheapest topic first, within the 800-unit budget.
- **rush**: open users first, all full by 120 s. Their failures run first so the 2-second back-off overlaps other work. Everyone else gets as many full briefs as still finish by 300 s; basic briefs fill the gaps at the end. Each user succeeds exactly once.

## One trade-off we made visible

In rush, packing as many full briefs as possible pushes the simulated p95 to about 295 s, against about 183 s for the baseline. We chose more people getting the full explanation, still inside every deadline. A team that prefers earlier delivery would cap full briefs lower.

## If the inputs doubled overnight

- **people, memory, context:** per-lookup work stays flat, because each lookup reads one route (about 50 rows). Loading grows in line with the files.
- **rush:** 24 workers could no longer give every open user a full brief by 120 s (about 40 workers would be needed). `rush.py` prints a clear warning naming how many open users miss the target, and still writes the best schedule it can. The fix is more workers, or basic briefs for some open users, which is a decision for the transport team.
