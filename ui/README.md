# Chief chat app (optional, not part of the scored output)

A chat page for both problems. The answers come from the `Renewal/` and `Mira/` code, unchanged. At start-up the API checks that code's answers against the committed `pilot.jsonl` (or `rollout.jsonl` with `--size 10000`).

## Before you start
- **Python 3.9+** (no packages) and **Node.js 20.19+ or 22.12+**.
- The kit data copied into `Renewal/data` and `Mira/data`, as in the [root README](../README.md), section 2.
- Optional: a Gemini key, either in the environment or as a `GEMINI_API_KEY=...` line in a `.env` file in the repository root.

## Run
Use two terminals, both starting in the repository root.
```sh
# terminal 1: the API on http://127.0.0.1:8765 (add --size 10000 for the 10,000-person data)
python3 ui/api/server.py
# terminal 2: the web page
cd ui/web && npm install && npm run dev
```
Open **http://127.0.0.1:5173**. The P1 and P2 tabs are separate chats.

## How to ask
Give your **work login** and the **time**, for example with the 1,000-person data:
- **P2:** `leena.das.e46014dc@tamarind.example, 4:12 pm`, then `Is 8% the full increase?`, `Which Kavya should I reply to?` or `and at 4:48 pm?`
- **P1:** `mira.sen@tamarind.example, 9:00 am`, then `Why Gate 7?` or `what did the plan say at 8:43?`

A name alone is not enough. For privacy, Chief looks people up only by their exact login, and never says whether a name exists or how many people there are.

## What the AI does and does not do
- **Code** works out who is asking and decides every answer. A computed answer never comes from AI.
- **Gemini** reads your words to find the login and time, writes the friendly replies, and explains answers. It never sees other people's records.
- **Code checks** each Gemini reply. If a follow-up contains a record ID or number that is not in the facts, Chief shows its own computed answer instead.
- **Without a key** (the top right says "Gemini off"): answers by login still work. The AI wording and follow-up explanations are off.
- The old page with every question listed is at **http://127.0.0.1:5173/#classic**.
