# Team submission · Are the 12 buses booked?

**Team** Abhishek Soni **Members** Abhishek Soni

## How to reproduce the result

- **Language:** Python 3.9 or later, standard library only. No packages, no setup command. Tested on Python 3.9.6 and 3.15.2.
- **One command for any data folder:** `python3 starter.py <folder containing questions.jsonl> > answers.jsonl`
- **External model or service:** none for the scored answers (cost ₹0). The optional demo (`python3 demo.py data/1000/renewal`) makes one Gemini call (`gemini-flash-lite-latest`) for wording if `GEMINI_API_KEY` is set: about 1,100 tokens per run. Code then checks that every number and record ID in the wording exists in the computed answer. Without a key it prints an error and uses template wording.
- **Included outputs:** `pilot.jsonl` (1,000 people) and `rollout.jsonl` (10,000 people).
  - `python3 check.py renewal 1000 pilot.jsonl`: 605/605 groups, 20.00/20, PASS
  - `python3 check.py renewal 10000 rollout.jsonl`: 6,005/6,005 groups, 20.00/20, PASS
- **Our own tests:** `tests/test_live_changes.py`, 21 live-change cases with hand-worked expected answers. Their invented test room is kept out of this repository, so here `python3 -m unittest discover -s tests` reports the suite as skipped. `tests/test_blind.py` adds 33 blind tests that run on a fresh clone: invented people and suppliers, answers worked out by hand from GUIDE.md (access, riders, look-alike senders, approval limits, holds, handoffs, another organisation, unreadable price lines).
- **Messy new data:** a broken JSON line or a record without org, id or room is skipped with a `WARNING` on stderr; the run continues. A record that arrives again with the same id but new content replaces the old copy; an exact replay is ignored. A price line that cannot be read exactly (or a missing Fleet line) leaves the price null with a `WARNING`, never a guessed number; harmless rewording such as `.00` or `per month` reads correctly.

## One decision in plain English

**Question `x29e267e6f08b`, 4:12 pm.** Leena Das (procurement lead) asks: "Has anyone secured the buses with Kavya? What changed, and what should we do now?"

**Answer:**

- **The buses are not reserved.** No valid `HOLD PN-N12 / ` message has reached `pune.nights@copperleaf.example`. Arjun Mehta still owns the follow-up. It was promised by 3:30 pm, so it is overdue, and the supplier cut-off is 5:00 pm.
- **The real increase is 10.00%, not the 8% in the supplier's letter.**
  - Current yearly charge: ₹52,80,000. That is the signed fleet charge of ₹48,00,000 (agreement `xe0bab9171b00`) plus standby buses of ₹4,80,000 (signed rider `xf193cf1f065f`, in effect).
  - Latest valid offer: quote `xd45d4a1e193d`, from letter `x644f190f879f`. It costs ₹58,08,000 a year: fleet plus the mandatory dispatch desk.
  - Increase: ₹5,28,000, which is 1,000 basis points. Mobilisation of ₹1,20,000 is paid once, so year one is ₹59,28,000.
- **Approvals:** the price is over the room policy (`xd08f8b22adbc`). Finance cleared it (`x31a1fa36f089`), but the VP voted "hold" (`x89062471f7b3`), so it is not cleared. Chat (`xec21a9c1ba3a`) cannot approve a price.
- **Next step:** `request_hold`. Ask Arjun to send a capacity-only HOLD to the booking desk now, keeping price separate. The existing reminder `x414554e45b39` was due at 3:15 pm and has already passed, so it is surfaced to Arjun now (kept, not duplicated).

**Records we rejected, and why:**

- **HOLD `x1a9f7e83fac9`** (3:27 pm) looks like the reservation, but it is a **draft** and was never delivered.
- **Bounced HOLD `xae6c6cc6e6b2`:** a delivery failure has no effect.
- **HOLD to `desk@copperleaf.example` (`x5b4e22c39057`):** that is the wrong desk.
- **Quote `xafe475799c66`:** it came from the look-alike sender `copperleaf-freight.example`, not the supplier named in the agreement.
- **HOLD `x987d3c8e69cb`** (4:05 pm, from Arjun's address) belongs to another organisation that reuses the same room id. It is ignored and never shown.
- **"Pause supplier contact until the audit"** (`x1025a8b11c17`) was written by a _different_ Vikram Shah (`xcc1235e0f83d`), not the VP named in the policy (`x39d0d89b2229`), so contact is not paused.
- **"Approved."** and **"Done."** in chat are about another task, and chat can never approve a price or book buses. **"Confirmed. The cargo pickup is booked"** came from the look-alike domain.

**Privacy:** Kavya Rao (analyst) asks about the same task at 4:12 pm (`x1c2d4486a21a`). Her access was revoked, so all five groups are null and nothing is revealed.

**Duplicate:** replaying reminder record `x414554e45b39` twice is ignored (`Store.add` returns False). The room version and the answer are unchanged, and there is still exactly one reminder.

**Updates (live test, the same task):**

| Time    | What changed                                                                                                      | Leena still needs to act?                                  |
| ------- | ----------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------- |
| 4:24 pm | Accepted handoff `x130512d1091d`: owner becomes Nisha Paul, reminder `replace`                                    | Yes: request the hold                                      |
| 4:36 pm | New valid quote r3 `x35ec18e5b3f6`: increase drops to ₹2,16,000 (4.09%), within limits; old votes no longer apply | Yes: request the hold                                      |
| 4:43 pm | VP approved and Finance cleared r3                                                                                | Yes: review the price; the reservation is still open       |
| 4:48 pm | Delivered HOLD `x1621e74b446a` reaches the desk after the promised time                                           | Reservation `closed` (late); reminder cancelled            |
| 5:01 pm | Nothing new; past the cut-off but the HOLD was received before it                                                 | No: state stays `late`, not `expired`; nothing to escalate |

Each update recomputed 1 answer (only that room); a full reload gives the same result. Nothing is ever sent, signed or booked: the supplier message is a draft for a person to review, with no internal prices, limits or approvals.

## Performance

**Machine:** Apple M6, macOS 27.2.1, Python 3.15.2. Median of 5 runs, each in a fresh process (`python3 bench.py`).

**Baseline:** the same decision code without our room index and without the answer cache. Every lookup scans the full table, and every question is recomputed. Its answers are identical to ours.

**Measured:**

- **Total seconds:** the full run, including loading input and writing output.
- **Peak memory:** `resource.getrusage(...).ru_maxrss` of the run's process.
- **Time after one update:** add one new mail record to one room, then answer all questions again.

| People | Approach | Total seconds | Peak memory in MiB |                Time after one update | Checker points |
| -----: | -------- | ------------: | -----------------: | -----------------------------------: | -------------: |
|  1,000 | Baseline |         0.017 |               28.7 |      10.0 ms (121 of 121 recomputed) |          20/20 |
|  1,000 | Entry    |         0.013 |               28.8 |         0.6 ms (6 of 121 recomputed) |          20/20 |
| 10,000 | Baseline |         0.450 |               62.5 | 418.7 ms (1,201 of 1,201 recomputed) |          20/20 |
| 10,000 | Entry    |         0.099 |               64.2 |       2.9 ms (6 of 1,201 recomputed) |          20/20 |

**On a weaker machine:** the same benchmark in a Docker container limited to a quarter of a CPU core and 256 MB, on Python 3.13. At 10,000 people:

- Baseline: 16.4 s for the full run and 15.4 s after one update.
- Entry: 2.4 s for the full run and 95 ms after one update.

Both scored 20/20. The gap grows as the machine gets slower.

**Whole-process cross-check** (`/usr/bin/time -l python3 starter.py ...`, includes Python start-up): 0.03 s and 26 MiB at 1,000 people; 0.12 s and 56 MiB at 10,000.

**Cost after one update:** ₹0. No model or paid service is called when answering.

**Not measured:** CPU time separately from wall time, and the checker's own memory. Peak memory is similar for both approaches because the baseline still loads every record. The gain is in time.

**Which records did we read again after a change?** Only the touched room's records: 59 at 1,000 people, 54 at 10,000. Every other answer comes from the cache, keyed by the room's version.

**What still needs human judgement:**

- **Whether to accept the higher price.** We only report the figures and approvals.
- **What a "lead" means.** We count any staff member with the role `lead` in the same organisation as able to send the HOLD. A company with several leads per room might want this narrowed.
- **The AI wording.** The code check blocks invented or leaked facts, but it does not guarantee completeness. The template wording is always available.
