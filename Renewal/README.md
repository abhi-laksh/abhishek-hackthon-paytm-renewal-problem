# Are the 12 buses booked? · Our entry

Chief answers Leena from the records she could see at the question's time: the right agreement, the real increase, who approved what, whether the HOLD reached the desk, and the next step. Every scored field is computed in plain Python. No model calls, no packages to install.

## Setup and run, step by step

### 1. What you need
| | Version | Notes |
| --- | --- | --- |
| Python | **3.9 or later** | Tested on 3.9.6 (macOS), 3.13.18 (Linux, Docker `python:3.13-slim`) and 3.15.2 (macOS). Standard library only. |
| Git | any | Only to clone; a ZIP download from GitHub works too. |
| Packages, database, internet, API key | **none** | No `pip install`. No database: records are indexed in memory for the run. |
| Docker (optional) | any recent | Only if you would rather not install Python. |

Check your Python: `python3 --version` (macOS/Linux) or `py --version` (Windows).

You also need **the kit's data** from the organisers' zip: `Renewal/data`, which holds `1000/renewal/` and `10000/renewal/`. It is not in this repository because it is the organisers' material, and `.gitignore` keeps it out.

### 2. Commands for your system
Replace `<KIT>` with the folder where you unzipped the organisers' kit.

**macOS / Linux (Terminal)**
```sh
git clone https://github.com/abhi-laksh/abhishek-hackthon-paytm-renewal-problem.git
cd abhishek-hackthon-paytm-renewal-problem/Renewal
cp -r <KIT>/Renewal/data ./data
python3 --version                                    # 3.9 or later
python3 starter.py data/1000/renewal > my-pilot.jsonl
python3 check.py renewal 1000 my-pilot.jsonl
python3 starter.py data/10000/renewal > my-rollout.jsonl
python3 check.py renewal 10000 my-rollout.jsonl
```

**Windows (Command Prompt, `cmd.exe`)**
```bat
git clone https://github.com/abhi-laksh/abhishek-hackthon-paytm-renewal-problem.git
cd abhishek-hackthon-paytm-renewal-problem/Renewal
xcopy /E /I <KIT>\Renewal\data data
set PYTHONUTF8=1
py --version
py starter.py data\1000\renewal > my-pilot.jsonl
py check.py renewal 1000 my-pilot.jsonl
py starter.py data\10000\renewal > my-rollout.jsonl
py check.py renewal 10000 my-rollout.jsonl
```
- Use Command Prompt or PowerShell 7+. **Windows PowerShell 5.1** saves `>` output as UTF-16, which `check.py` cannot read. If you must use it, run `cmd /c "py starter.py data\1000\renewal > my-pilot.jsonl"`.
- `set PYTHONUTF8=1` lets the demo print the rupee sign and arrows in the Windows console.
- Not run on Windows by us; the code uses only the standard library and plain ASCII output.

**Any OS with Docker (no Python install)**, from inside the cloned folder after copying the data:
```sh
docker run --rm -v "$PWD":/app -w /app python:3.13-slim sh -c "python starter.py data/1000/renewal > my-pilot.jsonl && python check.py renewal 1000 my-pilot.jsonl"
```
On Windows Command Prompt use `-v "%cd%":/app` instead of `-v "$PWD":/app`. Any command below runs the same way inside `sh -c "..."`.

### 3. What you should see
Each run takes well under a second at 1,000 people. Expected checker output:
```text
121/121 complete | 0 missing
agreement 121/121 | price 121/121 | approval 121/121 | followup 121/121 | next 121/121
Correct groups 605/605 | 20.00/20
PASS
...
Correct groups 6005/6005 | 20.00/20
PASS
```
`pilot.jsonl` and `rollout.jsonl` in this repository are the files we submitted; a fresh run reproduces them byte for byte (`cmp pilot.jsonl my-pilot.jsonl` on macOS/Linux or `fc /b pilot.jsonl my-pilot.jsonl` on Windows reports no difference).

### 4. New data
Any folder with the same 11 files works: `python3 starter.py <folder> > answers.jsonl`.
- A broken line or a record with a missing field is skipped with a `WARNING` on stderr; the run continues.
- Price lines tolerate harmless rewording (`.00`, `per month`, `Rs`/`₹`, any capitals). If the Fleet line is missing or a line for an item in the price cannot be read exactly, Chief prints `WARNING price left empty: ...` and leaves the price null rather than guess.
- A record that arrives twice is ignored; a corrected record (same id, new content) replaces the old one.
- A missing folder or file stops at once with `Missing input files in <folder>: ...`.

### 5. Demo, benchmark and tests (optional)
```sh
python3 demo.py data/1000/renewal --no-ai     # the full story on screen, no network
python3 bench.py                              # baseline vs entry, writes the table in BENCHMARK.md
python3 -m unittest discover -s tests -v      # 59 tests (21 skip on a fresh clone)
python3 -m unittest tests.test_blind -v       # 33 blind tests that run anywhere
```
- The demo can also ask Gemini to word the summary: set `GEMINI_API_KEY` in your environment and drop `--no-ai`. The code checks every number and record id in that wording against the facts; if the key is missing it prints a clear `ERROR` line and uses template wording. Nothing scored depends on it.
- 21 of the tests need our invented test room in `tests/data`, which is not committed, so on a fresh clone they report skipped; the 5 tests for price lines and demo wording run anywhere.

### 6. Troubleshooting
| You see | Do this |
| --- | --- |
| `Missing input files in data/1000/renewal: ...` | The kit data is not in `./data`; repeat step 2. |
| `python3: command not found` | Install Python 3.9+ from python.org, or use `python` / `py`. |
| `SyntaxError` | Your Python is older than 3.9; check `python3 --version`. |
| `FAIL` from `check.py` | Make sure `check.py` and the data come from the same kit; we never changed `check.py`. |

### Using your own AI assistant to run it
Paste this into Claude, ChatGPT or any coding assistant that can run commands:
```text
In this folder is a Python 3.9+ project with no dependencies. The organisers' kit data is at <path to kit>/Renewal/data.
1. Copy or link that folder to ./data.
2. Run: python3 starter.py data/1000/renewal > pilot.jsonl && python3 check.py renewal 1000 pilot.jsonl
3. Run: python3 starter.py data/10000/renewal > rollout.jsonl && python3 check.py renewal 10000 rollout.jsonl
4. Both must print PASS and 20.00/20. Then run: python3 demo.py data/1000/renewal --no-ai
Do not install packages and do not edit check.py or the data.
```

## Everything you can run

| Command | What it shows |
| --- | --- |
| `python3 demo.py data/1000/renewal` | Leena at 4:12 pm with evidence, the live test to 5:01 pm, a duplicate replay, and the drafted next step. Uses Gemini for wording if `GEMINI_API_KEY` is set, then checks that wording in code. Prints a clear error and uses template wording if the key is missing. Add `--no-ai` to skip it. |
| `python3 bench.py` | Baseline vs entry: total time, peak memory, time after one update, checker points. Results in `BENCHMARK.md`. |
| `python3 -m unittest discover -s tests -v` | 21 cases for live changes (later quote, bounced HOLD, revoked access, handoff, pause, replayed duplicate, corrected record, malformed record), which need our invented test room and are skipped on a fresh clone, plus 5 tests for price-line reading and demo wording, and 33 blind tests (`tests/test_blind.py`) that run anywhere. The blind tests use invented people, suppliers and a second organisation (not Leena or Kavya), with every expected amount worked out by hand from GUIDE.md, not from this code; the records live inside the test file. |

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
