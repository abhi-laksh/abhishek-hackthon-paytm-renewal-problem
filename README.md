# WorkElate x Paytm hackathon, 13 Dec 2026 · Team Abhishek Soni

**Our chosen problem is Problem 2, "Are the 12 buses booked?" (Renewal track), in [`Renewal/`](Renewal/).** We also solved Problem 1, "Will Mira catch her bus?", in [`Mira/`](Mira/).

Both are plain Python (standard library only: no packages, no database, no AI in the scored path). Both score **20.00/20** at 1,000 and 10,000 people with the organisers' own `check.py`.

| Folder | Problem | Details |
| --- | --- | --- |
| [`Renewal/`](Renewal/) | Problem 2, Renewal (**chosen**) | [Renewal/README.md](Renewal/README.md), [Renewal/SUBMISSION.md](Renewal/SUBMISSION.md) |
| [`Mira/`](Mira/) | Problem 1, Mira, plus four practice tracks | [Mira/README.md](Mira/README.md), [Mira/SUBMISSION.md](Mira/SUBMISSION.md) |
| [`ui/`](ui/) | Optional chat app to ask both problems | [ui/README.md](ui/README.md) |

## 1. What you need
- **Python 3.9 or newer.** Nothing to install. On Windows use `py` instead of `python3`.
- **The organisers' kit** (the zip). Below, `<KIT>` means the folder you unzipped it into. It contains `Renewal/data` and `Mira/data`.
- Only for the optional chat app: **Node.js 20.19+ or 22.12+**.

## 2. Get the code and put the data in place
The kit data is **not** in this repository (it is the organisers' material; `.gitignore` keeps it out). Copy it in once:
```sh
git clone https://github.com/abhi-laksh/abhishek-hackthon-paytm-renewal-problem.git
cd abhishek-hackthon-paytm-renewal-problem
cp -r <KIT>/Renewal/data Renewal/data
cp -r <KIT>/Mira/data Mira/data
cp -r <KIT>/Mira/practice/data Mira/practice/data      # optional: only for Mira's practice tracks
```
Afterwards these folders must exist (each holds the kit's `.jsonl` files, such as `questions.jsonl`):
```
Renewal/data/1000/renewal/      Renewal/data/10000/renewal/
Mira/data/1000/shuttle/         Mira/data/10000/shuttle/
```
On Windows, use `xcopy /E /I <KIT>\Renewal\data Renewal\data` (and the same for Mira) in place of `cp -r`.

## 3. Check that it qualifies
Run these from the repository root. Each `check.py` line must end with **`PASS`**, and each test run must end with **`OK`**.
```sh
cd Renewal                                   # Problem 2 (chosen)
python3 starter.py data/1000/renewal  > my-pilot.jsonl   && python3 check.py renewal 1000  my-pilot.jsonl
python3 starter.py data/10000/renewal > my-rollout.jsonl && python3 check.py renewal 10000 my-rollout.jsonl
python3 bench.py                             # baseline vs ours: run time, peak memory, time after one update
python3 -m unittest discover -s tests        # OK (some tests are skipped on a fresh clone; that is expected)
python3 demo.py data/1000/renewal --no-ai    # Leena from 4:12 to 5:01 pm: evidence, duplicate replay, drafts
cd ..

cd Mira                                      # Problem 1
python3 starter.py data/1000/shuttle  > my-pilot.jsonl   && python3 check.py shuttle 1000  my-pilot.jsonl
python3 starter.py data/10000/shuttle > my-rollout.jsonl && python3 check.py shuttle 10000 my-rollout.jsonl
python3 -m unittest discover -s tests        # OK
python3 bench.py                             # slow: the 10,000-person baseline alone takes 6+ minutes
cd ..
```
- `check.py` in each folder is byte-identical to the kit's, and our code never reads it.
- The committed `pilot.jsonl` and `rollout.jsonl` are our submitted outputs. The commands above write fresh copies named `my-*.jsonl`, so the committed ones are left untouched.
- `demo.py` without `--no-ai` uses Gemini for wording only, if a key is set (see section 5).

## 4. Run on new data
`starter.py` takes **any folder** holding the kit's `.jsonl` files with the same names as in the kit. The folder can be anywhere; it is only read, never changed.
```sh
python3 Renewal/starter.py /path/to/new/renewal-folder > answers.jsonl
python3 Mira/starter.py    /path/to/new/shuttle-folder > answers.jsonl
```
- One JSON line per question is written to `answers.jsonl`.
- If a required file is missing, it stops and names the file.
- A bad record or question is reported on the screen (stderr), and every other answer still comes out.

## 5. Chat app (optional)
Ask either problem in plain chat. Use two terminals, both starting in the repository root.
```sh
# terminal 1: the API (Python only); add --size 10000 to use the 10,000-person data
python3 ui/api/server.py
# terminal 2: the web page
cd ui/web && npm install && npm run dev
```
Open **http://127.0.0.1:5173**, pick a tab, and give a work login and a time. For example, with the 1,000-person data:
- **P2 tab:** `leena.das.e46014dc@tamarind.example, 4:12 pm`, then follow-ups such as `Is 8% the full increase?` or `and at 4:48 pm?`
- **P1 tab:** `mira.sen@tamarind.example, 9:00 am`, then `what did the plan say at 8:43?`

How the AI is used:
- Answers are computed by the scored code; no AI decides them.
- Gemini only words the replies and explains them. Code checks every ID and number it writes.
- For privacy, people are looked up only by their exact work login, never by name.
- Gemini needs `GEMINI_API_KEY`, either in the environment or as a `GEMINI_API_KEY=...` line in a `.env` file in the repository root. Without a key, answers by login still work; only the AI wording and explanations are off.

## Results
| | Renewal | Mira |
| --- | --- | --- |
| Checker, 1,000 / 10,000 people | 20/20 · 20/20 | 20/20 · 20/20 |
| Full run at 10,000, baseline vs ours | 0.45 s vs 0.10 s | 368 s vs 0.63 s |
| After one live update at 10,000 | 419 ms vs 2.9 ms | 362 s vs 35 ms |

Docker commands, Windows details and troubleshooting are in each folder's README.
