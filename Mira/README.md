# Will Mira catch her bus? · Our entry

Chief answers each rider separately, from the records visible at the question's time. It works out who is asking, which boarding pass is theirs, which gate is confirmed, and whether a personal note may still be shown. Every scored field is computed in plain Python. No model calls, no packages to install.

## Run it (Python 3.9 or later, standard library only)

Put the kit's `data` folder next to this file, then:

```sh
python3 starter.py data/1000/shuttle > pilot.jsonl
python3 check.py shuttle 1000 pilot.jsonl          # 20/20 PASS
python3 starter.py data/10000/shuttle > rollout.jsonl
python3 check.py shuttle 10000 rollout.jsonl       # 20/20 PASS
```

Any other folder with the same files works the same way: `python3 starter.py <folder> > answers.jsonl`.

| Command | What it shows |
| --- | --- |
| `python3 demo.py data/1000/shuttle` | Mira's morning at 8:43, 8:52, 8:53, 8:54, 9:00 and 9:03 with evidence, a rejected tempting record, the forgotten note kept out, a duplicate replay and a live change, and the message each rider would get (draft, not sent). Use `data/10000/shuttle` to compare Mira and Robin at 9:00. |
| `python3 bench.py` | Baseline vs entry: total time, peak memory, time after one update, checker points. Results in `BENCHMARK.md`. |
| `practice/` | All four optional practice tracks, solved and passing their own checker. See [practice/README.md](practice/README.md). |

## How it is built

| File | Role |
| --- | --- |
| `starter.py` | The kit's starter with `prepare()` and `answer()` filled in. A bad line or a failing question gives a warning and nulls for that question; the run never stops. |
| `chief/store.py` | Loads records once, indexed by organisation and address, staff member or trip. Ignores an exact replay, applies a corrected record, skips a malformed one with a warning. |
| `chief/engine.py` | Runs the four decisions. Each cached answer remembers the versions of the keys it read, so a live record recomputes only the questions that touched it. |
| `chief/identity.py` | The login must match exactly one active alias at that instant (case-insensitive, start inclusive, end exclusive). Otherwise everything is null. |
| `chief/passage.py` | Only ticket-desk mail, sent and received by question time, addressed to this same person at the time it was sent. Highest pass number wins. A cancellation keeps the proof with no trip. |
| `chief/decision.py` | The newest approved sheet and the newest confirmed marshal check, ranked separately. A gate only when both agree; otherwise "check with the transport desk". |
| `chief/note.py` | The rider's latest personal note, with start and forget applied at request time. A forgotten note never comes back, even from the cache. |
| `chief/timeutil.py` | Time rules: offsets, inclusive starts, exclusive ends, India time to the minute. |

Nothing is ever sent. All records are fictional.
