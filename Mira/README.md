# Will Mira catch her bus? · Our entry

Chief answers each rider separately, from the records visible at the question's time. It works out who is asking, which boarding pass is theirs, which gate is confirmed, and whether a personal note may still be shown. Every scored field is computed in plain Python. No model calls, no packages to install.

## Setup and run, step by step

### 1. What you need
| | Version | Notes |
| --- | --- | --- |
| Python | **3.9 or later** | Tested on 3.9.6 (macOS), 3.13.18 (Linux, Docker `python:3.13-slim`) and 3.15.2 (macOS). Standard library only. |
| Git | any | Only to clone; a ZIP download from GitHub works too. |
| Packages, database, internet, API key | **none** | No `pip install`. No database: records are indexed in memory for the run. |
| Docker (optional) | any recent | Only if you would rather not install Python. |

Check your Python: `python3 --version` (macOS/Linux) or `py --version` (Windows).

You also need **the kit's data** from the organisers' zip: `Mira/data` (holds `1000/shuttle/` and `10000/shuttle/`), and `Mira/practice/data` for the optional practice tracks. It is not in this repository because it is the organisers' material, and `.gitignore` keeps it out.

### 2. Commands for your system
Replace `<KIT>` with the folder where you unzipped the organisers' kit.

**macOS / Linux (Terminal)**
```sh
git clone https://github.com/abhi-laksh/abhishek-hackthon-paytm-renewal-problem.git
cd abhishek-hackthon-paytm-renewal-problem/Mira
cp -r <KIT>/Mira/data ./data
cp -r <KIT>/Mira/practice/data ./practice/data     # only for the practice tracks
python3 --version                                    # 3.9 or later
python3 starter.py data/1000/shuttle > my-pilot.jsonl
python3 check.py shuttle 1000 my-pilot.jsonl
python3 starter.py data/10000/shuttle > my-rollout.jsonl
python3 check.py shuttle 10000 my-rollout.jsonl
```

**Windows (Command Prompt, `cmd.exe`)**
```bat
git clone https://github.com/abhi-laksh/abhishek-hackthon-paytm-renewal-problem.git
cd abhishek-hackthon-paytm-renewal-problem/Mira
xcopy /E /I <KIT>\Mira\data data
xcopy /E /I <KIT>\Mira\practice\data practice\data
set PYTHONUTF8=1
py --version
py starter.py data\1000\shuttle > my-pilot.jsonl
py check.py shuttle 1000 my-pilot.jsonl
py starter.py data\10000\shuttle > my-rollout.jsonl
py check.py shuttle 10000 my-rollout.jsonl
```
- Use Command Prompt or PowerShell 7+. **Windows PowerShell 5.1** saves `>` output as UTF-16, which `check.py` cannot read. If you must use it, run `cmd /c "py starter.py data\1000\shuttle > my-pilot.jsonl"`.
- `set PYTHONUTF8=1` lets the demo print the rupee sign and arrows in the Windows console.
- Not run on Windows by us; the code uses only the standard library and plain ASCII output.

**Any OS with Docker (no Python install)**, from inside the cloned folder after copying the data:
```sh
docker run --rm -v "$PWD":/app -w /app python:3.13-slim sh -c "python starter.py data/1000/shuttle > my-pilot.jsonl && python check.py shuttle 1000 my-pilot.jsonl"
```
On Windows Command Prompt use `-v "%cd%":/app` instead of `-v "$PWD":/app`. Any command below runs the same way inside `sh -c "..."`.

### 3. What you should see
Each run takes well under a second at 1,000 people. Expected checker output:
```text
1113/1113 complete | 0 missing
identity 1113/1113 | passage 1113/1113 | decision 1113/1113 | note 1113/1113
Correct groups 4452/4452 | 20.00/20
PASS
...
Correct groups 44500/44500 | 20.00/20
PASS
```
`pilot.jsonl` and `rollout.jsonl` in this repository are the files we submitted; a fresh run reproduces them byte for byte (`cmp pilot.jsonl my-pilot.jsonl` on macOS/Linux or `fc /b pilot.jsonl my-pilot.jsonl` on Windows reports no difference).

### 4. New data
Any folder with the same 6 files works: `python3 starter.py <folder> > answers.jsonl`.
- A broken line, a missing field or an unreadable time is skipped with a `WARNING` on stderr; the run continues.
- An exact replay is ignored (the run prints how many). Two different copies of one id give a `WARNING`, and the winner never depends on line order: higher revision, then later time, then a fixed tie-break.
- A forget is sticky: once any copy of a note says it was forgotten, no other copy can bring it back.
- Files saved with a byte-order mark (Excel, Windows tools) read normally.
- A missing folder or file stops at once with `Missing input files in <folder>: ...`.

### 5. Practice tracks (optional)
Run from the `practice` folder; each prints `PASS` from the kit's own checker.
```sh
cd practice
python3 solve.py people  data/1000 > people.jsonl  && python3 check.py people  1000 people.jsonl
python3 solve.py memory  data/1000 > memory.jsonl  && python3 check.py memory  1000 memory.jsonl
python3 solve.py context data/1000 > context.jsonl && python3 check.py context 1000 context.jsonl
python3 solve.py rush    data/1000 > rush.jsonl    && python3 check.py rush    1000 rush.jsonl
python3 solve.py rush    data/10000 --workers 20 > rush20.jsonl && python3 check.py rush 10000 rush20.jsonl --workers 20
cd ..
```
Use `data/10000` and `10000` for the large size. Results and design notes: [practice/README.md](practice/README.md).

### 6. Demo and benchmark (optional)
```sh
python3 demo.py data/1000/shuttle      # Mira's morning, 8:43 to 9:03, with evidence
python3 demo.py data/10000/shuttle     # adds Mira vs Robin at 9:00
python3 bench.py                       # baseline vs entry; the 10,000 baseline alone takes 6+ minutes
```
For other data, `demo.py` takes `--login`, `--rider-name`, `--rider-route` and `--at`.

### 7. Troubleshooting
| You see | Do this |
| --- | --- |
| `Missing input files in data/1000/shuttle: ...` | The kit data is not in `./data`; repeat step 2. |
| `No such data folder: data/1000` (practice) | Copy the kit's `Mira/practice/data` to `./practice/data` and run from `practice/`. |
| `python3: command not found` | Install Python 3.9+ from python.org, or use `python` / `py`. |
| `SyntaxError` | Your Python is older than 3.9; check `python3 --version`. |
| `FAIL` from `check.py` | Make sure `check.py` and the data come from the same kit; we never changed either. |

### Using your own AI assistant to run it
Paste this into Claude, ChatGPT or any coding assistant that can run commands:
```text
In this folder is a Python 3.9+ project with no dependencies. The organisers' kit is at <path to kit>/Mira.
1. Copy or link <kit>/Mira/data to ./data and <kit>/Mira/practice/data to ./practice/data.
2. Run: python3 starter.py data/1000/shuttle > pilot.jsonl && python3 check.py shuttle 1000 pilot.jsonl
3. Run: python3 starter.py data/10000/shuttle > rollout.jsonl && python3 check.py shuttle 10000 rollout.jsonl
4. In practice/, run python3 solve.py <track> data/1000 > out.jsonl && python3 check.py <track> 1000 out.jsonl
   for track in people, memory, context, rush.
5. Every check must print PASS. Then run: python3 demo.py data/1000/shuttle
Do not install packages and do not edit check.py or the data.
```

## Everything you can run

| Command | What it shows |
| --- | --- |
| `python3 demo.py data/1000/shuttle` | Mira's morning at 8:43, 8:52, 8:53, 8:54, 9:00 and 9:03 with evidence, a rejected tempting record, the forgotten note kept out, a duplicate replay and a live change, and the message each rider would get (draft, not sent). Use `data/10000/shuttle` to compare Mira and Robin at 9:00. |
| `python3 bench.py` | Baseline vs entry: total time, peak memory, time after one update, checker points. Results in `BENCHMARK.md`. |
| `python3 -m unittest tests.test_blind -v` | 36 blind tests on invented riders (not Mira): same names, reused addresses, look-alike senders, late mail, pass ties and cancels, sheet vs boarding-staff disagreement, forgotten notes, another organisation with the same ids. Expected answers were worked out by hand from GUIDE.md, not from this code; the records live inside the test file, so it runs on a fresh clone. `python3 -m unittest discover -s tests` runs all 42. |
| `practice/` | All four optional practice tracks, solved and passing their own checker. See [practice/README.md](practice/README.md). |

## How it is built

| File | Role |
| --- | --- |
| `starter.py` | The kit's starter with `prepare()` and `answer()` filled in. A bad line or a failing question gives a warning and nulls for that question; the run never stops. |
| `chief/store.py` | Loads records once, indexed by organisation and address, staff member or trip. Ignores an exact replay; resolves two copies of one id by revision and time, never by line order, with a warning; keeps a forget once seen; skips a malformed record with a warning naming the field. |
| `chief/engine.py` | Runs the four decisions. Each cached answer remembers the versions of the keys it read, so a live record recomputes only the questions that touched it. |
| `chief/identity.py` | The login must match exactly one active alias at that instant (case-insensitive, start inclusive, end exclusive). Otherwise everything is null. |
| `chief/passage.py` | Only ticket-desk mail, sent and received by question time, addressed to this same person at the time it was sent. Highest pass number wins. A cancellation keeps the proof with no trip. |
| `chief/decision.py` | The newest approved sheet and the newest confirmed marshal check, ranked separately. A gate only when both agree; otherwise "check with the transport desk". |
| `chief/note.py` | The rider's latest personal note, with start and forget applied at request time. A forgotten note never comes back, even from the cache. |
| `chief/timeutil.py` | Time rules: offsets, inclusive starts, exclusive ends, India time to the minute. |

Nothing is ever sent. All records are fictional.
