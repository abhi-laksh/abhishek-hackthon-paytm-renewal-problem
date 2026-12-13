# Are the 12 buses booked? · Our entry

Chief answers Leena from the records she could see at the question's time: the right agreement, the real increase, who approved what, whether the HOLD reached the desk, and the next step. Every scored field is computed in plain Python. No model calls, no packages to install.

## Run it (Python 3.9 or later, standard library only)

Put the kit's `data` folder next to this file, then:

```sh
python3 starter.py data/1000/renewal > pilot.jsonl
python3 check.py renewal 1000 pilot.jsonl          # 20/20 PASS
python3 starter.py data/10000/renewal > rollout.jsonl
python3 check.py renewal 10000 rollout.jsonl       # 20/20 PASS
```

Any other folder with the same files works the same way: `python3 starter.py <folder> > answers.jsonl`.

| Command | What it shows |
| --- | --- |
| `python3 demo.py data/1000/renewal` | Leena at 4:12 pm with evidence, the live test to 5:01 pm, a duplicate replay, and the drafted next step. Uses Gemini for wording if `GEMINI_API_KEY` is set, then checks that wording in code. Prints a clear error and uses template wording if the key is missing. Add `--no-ai` to skip it. |
| `python3 bench.py` | Baseline vs entry: total time, peak memory, time after one update, checker points. Results in `BENCHMARK.md`. |
| `python3 -m unittest discover -s tests -v` | 21 cases for live changes: later quote, bounced HOLD, revoked access, handoff, pause, replayed duplicate, corrected record, malformed record. They need our invented test room, which is not in this repository, so here they report skipped. |

## How it is built

| File | Role |
| --- | --- |
| `starter.py` | The kit's starter with `prepare()` and `answer()` filled in. One bad record answers that question with nulls and a warning; it never stops the run. |
| `chief/store.py` | Loads records once, indexed by organisation and room. Ignores a replayed duplicate. Tracks a version per room. |
| `chief/engine.py` | Checks access first (no grant means no details), then runs the five decisions. Caches answers by room version, so a live update recomputes only that room. |
| `chief/agreement.py` | Signed agreement, latest signed rider per series already in effect, original and current annual charges. |
| `chief/price.py` | Highest issued quote for this agreement and lot, attached to a received email from the named supplier, still accessible. Increase and basis points with exact fractions. |
| `chief/approval.py` | Latest room policy, Finance and VP votes on that exact quote, limits, and the VP's pause instruction. |
| `chief/followup.py` | Owner after accepted handoffs, and the first delivered `HOLD <lot> / ` to the booking desk before the cut-off. |
| `chief/next_step.py` | The guide's action table in order, and one reminder per task. |
| `chief/timeutil.py`, `chief/money.py` | Time rules (offsets, inclusive starts, exclusive ends) and rupee parsing. |

Nothing is ever sent, signed or booked. All records are fictional.
