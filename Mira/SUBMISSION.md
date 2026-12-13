# Team submission · Will Mira catch her bus?

**Team** Abhishek Soni **Members** Abhishek Soni

## How to reproduce the result

- **Language:** Python 3.9 or later, standard library only. No packages, no setup command. Tested on Python 3.9.6 and 3.15.2.
- **One command for any data folder:** `python3 starter.py <folder containing questions.jsonl> > answers.jsonl`
- **External model or service:** none. No model calls anywhere, cost ₹0. Nothing is sent.
- **Included outputs:** `pilot.jsonl` (1,000 people) and `rollout.jsonl` (10,000 people).
  - `python3 check.py shuttle 1000 pilot.jsonl`: 1,113/1,113 questions, every group correct, 20.00/20, PASS
  - `python3 check.py shuttle 10000 rollout.jsonl`: 11,125/11,125 questions, every group correct, 20.00/20, PASS
- **Messy new data:** a broken JSON line, or a record with a missing field or an unreadable time, is skipped with a `WARNING` on stderr; the run continues. A failing question gets nulls and a warning. An exact replay is ignored. Two different copies of one id are reported and resolved by revision and time, never by line order. A forget is sticky: an older copy of a note cannot bring it back. Files with a byte-order mark read normally. `python3 -m unittest discover -s tests` runs these cases on invented records, plus 36 blind tests (`tests/test_blind.py`) for riders other than Mira, with answers worked out by hand from GUIDE.md.
- **Demo:** `python3 demo.py data/1000/shuttle`, and `data/10000/shuttle` for Mira and Robin at 9:00.
- **Practice tracks (optional):** all four are solved and pass their own checker at both sizes. See `practice/README.md`.

## One decision in plain English

**Mira asks at 8:52 and again at 8:53: "I'm at Gate 4. Where should I go?"** (pilot questions `xea9e1cec7cb9` and `x038050d17e3f`; at 8:53 she typed her login in capitals).

- **Who is asking:** seven active people are named Mira Sen. Chief never matches by name. Her login matches exactly one active alias row at that instant (`xbe4f3cfa73f6`), which belongs to staff `U00803`.
- **Her pass:** mail `x8856150b7694` from the ticket desk, sent and received at 8:40, reads `Pass 7 | Board trip26344870def3 | 2026-12-14`. The address belonged to her when it was sent.
- **8:52, "We're still checking your gate. Please ask the transport desk."** The transport sheet moved R017 to Gate 7 at 8:52 (`xbc3fdffec541`, revision 5, approved). The old boarding-staff confirmation of Gate 4 (`xd05aec2f7ba4`) ended at 8:52, and no new one is visible yet. A sheet alone cannot move her.
- **8:53, "Route R017: walk to Gate 7. Your bus leaves at 9:10 am."** The boarding staff confirm Gate 7 (`x05a9ea6c97a7`, revision 5). Sheet and confirmation now agree.

**Records we rejected, and why:**
- **Her own email still says Gate 4.** It was right when sent at 8:40, but an email never decides the gate. Only the approved sheet and the confirmed boarding-staff record do.
- **Mail `x1deff55f7fe9` shows Pass 17,** higher than her Pass 7, so it is tempting. It was not received until 9:04, after every question up to 9:03.
- **Mail `xea79c7ace5b1` at 8:53** quotes a pass line, but it came from `dispatch-chat@works.example`, not the ticket desk, and the pass is only a quoted reply.
- **Mail `xef918f709803` at 8:58** went to an address that belonged to Priya Rao when it was sent at 7:11, not to Mira.
- **At 8:54 a new sheet says Gate 4,** but it is a draft (`x9939a2907a80`). A Gate 4 boarding-staff record (`x48ad3e255b7f`) has its access ending at the same minute, so it is never visible. The answer stays Gate 7.

**Robin vs Mira at 9:00** (10,000 people): Mira (R017) walks to Gate 7 and Robin Kaur (R070) stays at Gate 4. Each answer comes only from that rider's own pass and trip.

**Forget:** Mira's personal note (`xca8acd885385`) is in her answer from 8:43 to 8:53. She asks Chief to forget it at 8:54. From 8:54 the note is null, even though earlier answers were cached first. The demo never prints its text and checks its own transcript to confirm that.

**Duplicate:** replaying the sheet `xbc3fdffec541` twice is ignored (`Store.add` returns False). No answer is recomputed and every answer is unchanged.

**Update:** a simulated new boarding-staff record at 9:02 saying Gate 4 recomputes only the 54 questions that read that trip, out of 1,113. Mira at 9:03 then hears "We're still checking your gate. Please ask the transport desk." A full reload gives the same answers.

## Performance

**Machine:** Apple M6, macOS 27.2.1, Python 3.15.2. Median of 3 runs, each in a fresh process (`python3 bench.py`). The 10,000-person baseline ran once, because a single run takes over 6 minutes.

**Baseline:** the same decision code with no indexes and no cache. Every lookup scans the full tables and every question is recomputed. Its answers are byte-identical to ours.

**Measured:**
- **Total seconds:** the full run, including loading input and writing output.
- **Peak memory:** `resource.getrusage(...).ru_maxrss` of the run's process.
- **Time after one update:** add one new sheet revision, then answer all questions again.

| People | Approach | Total seconds | Peak memory in MiB | Time after one update | Checker points |
| ---: | --- | ---: | ---: | ---: | ---: |
| 1,000 | Baseline | 3.325 | 44.0 | 3,285 ms (1,113 of 1,113 recomputed) | 20/20 |
| 1,000 | Entry | 0.052 | 46.6 | 3.9 ms (50 of 1,113 recomputed) | 20/20 |
| 10,000 | Baseline | 368.132 | 219.8 | 362 s (11,125 of 11,125 recomputed) | 20/20 |
| 10,000 | Entry | 0.627 | 250.3 | 35.2 ms (54 of 11,125 recomputed) | 20/20 |

**Cost after one update:** ₹0. No model or paid service is called.

**Not measured:** CPU time separately from wall time, and the checker's own memory. Peak memory is similar for both approaches because both load every record; the gain is in time.

**Which records did we read again after a change?** Only records under the keys the new record touches: the trip for a transport record, the address for a mail, the person for an alias, staff or note record. Each cached answer remembers the versions of the keys it read, and only those answers are recomputed.

**What still needs human judgement:**
- **When sheet and boarding staff disagree,** or the confirmation is missing, Chief does not guess. It tells the rider to ask the transport desk.
- **Pass format.** A pass is read only from the exact first line `Pass N | Board TRIP | date` or `Pass N | Cancel | date` from the ticket desk. A differently worded pass would be ignored, by design.
