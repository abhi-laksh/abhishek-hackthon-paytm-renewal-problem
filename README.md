# WorkElate x Paytm hackathon, 13 Dec 2026 · Team Abhishek Soni

Two challenges, one folder each. Both are plain Python 3.9+ (standard library only, no database, no packages, no AI in the scored path) and both score **20.00/20** at 1,000 and 10,000 people with the organisers' own `check.py`.

| Folder | Challenge | Start here |
| --- | --- | --- |
| [`Renewal/`](Renewal/) | Problem 2: "Are the 12 buses booked?" (Renewal track) | [Renewal/README.md](Renewal/README.md), [Renewal/SUBMISSION.md](Renewal/SUBMISSION.md) |
| [`Mira/`](Mira/) | Problem 1: "Will Mira catch her bus?", plus all four practice tracks | [Mira/README.md](Mira/README.md), [Mira/SUBMISSION.md](Mira/SUBMISSION.md) |

## Quick start
```sh
git clone https://github.com/abhi-laksh/abhishek-hackthon-paytm-renewal-problem.git
cd abhishek-hackthon-paytm-renewal-problem
cp -r <KIT>/Renewal/data Renewal/data
cp -r <KIT>/Mira/data Mira/data
cp -r <KIT>/Mira/practice/data Mira/practice/data
cd Renewal && python3 starter.py data/1000/renewal > my-pilot.jsonl && python3 check.py renewal 1000 my-pilot.jsonl && cd ..
cd Mira && python3 starter.py data/1000/shuttle > my-pilot.jsonl && python3 check.py shuttle 1000 my-pilot.jsonl && cd ..
```
`<KIT>` is the folder where the organisers' zip was unpacked.

## Where the data goes
The kit data is **not** in this repository: it is the organisers' material, and `.gitignore` keeps it out. Copy it in as above, so the layout is:

```
Renewal/data/1000/renewal/*.jsonl     Renewal/data/10000/renewal/*.jsonl
Mira/data/1000/shuttle/*.jsonl        Mira/data/10000/shuttle/*.jsonl
Mira/practice/data/...                (optional, practice tracks only)
```
`check.py`, `bench.py`, `demo.py` and the chat app (`ui/`) read from these places.

## Run on your own data
`starter.py` takes **any folder** holding the kit's `.jsonl` files (same names as in the kit). It can live anywhere; nothing is copied or changed:
```sh
python3 Renewal/starter.py /path/to/your/renewal-folder > answers.jsonl
python3 Mira/starter.py    /path/to/your/shuttle-folder > answers.jsonl
```
If a file is missing it says which one. A bad record or question is reported on stderr and the rest still come out.

## Check that it qualifies
From the repository root, after copying the data. Each checker line must print `PASS`, each test run `OK`.
```sh
cd Renewal                                   # Problem 2 (chosen)
python3 starter.py data/1000/renewal  > my-pilot.jsonl   && python3 check.py renewal 1000  my-pilot.jsonl
python3 starter.py data/10000/renewal > my-rollout.jsonl && python3 check.py renewal 10000 my-rollout.jsonl
python3 bench.py                             # baseline vs ours: time, peak memory, time after one update
python3 -m unittest discover -s tests        # incl. 33 blind tests on invented people
python3 demo.py data/1000/renewal --no-ai    # Leena 4:12 to 5:01 pm, evidence, duplicate replay, drafts
cd ../Mira                                   # Problem 1
python3 starter.py data/1000/shuttle  > my-pilot.jsonl   && python3 check.py shuttle 1000  my-pilot.jsonl
python3 starter.py data/10000/shuttle > my-rollout.jsonl && python3 check.py shuttle 10000 my-rollout.jsonl
python3 bench.py                             # slow: the 10,000 baseline alone takes 6+ minutes
python3 -m unittest discover -s tests
```
`check.py` in each folder is byte-identical to the kit's; our code never reads it. The scored path makes no network or AI calls.

## Chat app (optional)
Ask both problems in plain chat, logging in with a work login (for example `leena.das.e46014dc@tamarind.example`, 4:12 pm). See [ui/README.md](ui/README.md).
```sh
python3 ui/api/server.py                     # terminal 1: http://127.0.0.1:8765 (add --size 10000 for the large data)
cd ui/web && npm install && npm run dev      # terminal 2: open http://127.0.0.1:5173
```
Answers come from the scored code. Gemini (`GEMINI_API_KEY` in the environment or a `.env` file) only words replies and explains them, and code checks every ID and number it writes. Without a key, answers still work. The kit data is not in this repository. Windows, Docker and every other command are in each folder's README.

| | Renewal | Mira |
| --- | --- | --- |
| Checker, 1,000 / 10,000 people | 20/20 · 20/20 | 20/20 · 20/20 |
| Full run at 10,000, baseline vs ours | 0.45 s vs 0.10 s | 368 s vs 0.63 s |
| After one live update at 10,000 | 419 ms vs 2.9 ms | 362 s vs 35 ms |
