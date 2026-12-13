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
`<KIT>` is the folder where the organisers' zip was unpacked. The kit data is not in this repository. Windows, Docker and every other command are in each folder's README.

| | Renewal | Mira |
| --- | --- | --- |
| Checker, 1,000 / 10,000 people | 20/20 · 20/20 | 20/20 · 20/20 |
| Full run at 10,000, baseline vs ours | 0.45 s vs 0.10 s | 368 s vs 0.63 s |
| After one live update at 10,000 | 419 ms vs 2.9 ms | 362 s vs 35 ms |
