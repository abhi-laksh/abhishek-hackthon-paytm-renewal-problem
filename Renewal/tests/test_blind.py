"""Blind end-to-end tests on an invented world (people, supplier, lot and ids are all made up).

Every expected value below was worked out by hand from zip-file/Renewal/GUIDE.md alone, not from
the entry's code. The records live inline so the tests run on a fresh clone with no data folder.
All times are Monday 14 December 2026, India time (+05:30) unless an offset is written out.

WORLD
  Org TW, room t-room-1, task t-task-1 (owner Nikhil Arora, due 14:30, so reminder time 14:15).
  Supplier Bluepine Travels, sender rhea.menon@bluepine.example, desk desk.q1@bluepine.example,
  cut-off 17:30, lot lotbp4417aa. Lead Sara Thomas. Other buyer Omar Pillai. VP Victor Rao,
  Finance Fiona Das. Revoked analyst Tanvi Bose. Wes Iyer has no access row.

AGREEMENT (GUIDE: "The original annual charge is Fleet alone"; monthly lines are x 12)
  Fleet INR 5,00,000 / month.  original = 500,000 x 12 = 6,000,000.
  Riders (latest signed copy per series, "at" and "effective" both <= question time, ordered by
  "at" after parsing offsets):
    series B: b1 at 09:00+05:30 on 12 Dec (= 03:30 UTC) Standby 40,000
              b2 at 04:00+00:00 on 12 Dec (= 09:30 IST) Standby 30,000  <- later instant, wins.
              A string sort would wrongly pick b1, so this checks the offset parsing.
              b3 (signed, effective 2027-01-01) Standby 80,000 is not yet in effect: ignored.
    series C: c1 Service credit 5,000 / month.
    series D: draft Standby 99,000: ignored.   (fit-out lines are excluded by the GUIDE)
  current = (500,000 + 30,000 - 5,000) x 12 = 525,000 x 12 = 6,300,000.   riders = [b2, c1]

PRICE (Fleet + mandatory Dispatch vs current; Mobilisation once in year one; GPS and deposit out)
  Quote r4: Fleet 5,40,000/month, Dispatch 8,000/month, Mobilisation 1,50,000 once.
    annual   = (540,000 + 8,000) x 12 = 548,000 x 12 = 6,576,000
    increase = 6,576,000 - 6,300,000 = 276,000
    bps      = 10,000 x 276,000 / 6,300,000 = 438.095... -> 438
    year_one = 6,576,000 + 150,000 = 6,726,000
  r4 arrives in two mails from the real sender (11:00 and 11:40): "cite the most recent
  qualifying email", so letter = the 11:40 one once it exists.
  Quote r5 (yearly line): Fleet 66,00,000/year, Dispatch 6,000/month, Mobilisation 1,00,000.
    annual = 6,600,000 + 72,000 = 6,672,000.
    vs current 6,300,000: increase 372,000, bps = 372,000/630 = 590.476 -> 590, year_one 6,772,000.
    vs current 6,540,000 (rider b4 Standby 50,000: (500,000 + 50,000 - 5,000) x 12 = 6,540,000):
      increase 132,000, bps = 132,000/654 = 201.835 -> 202, year_one 6,772,000.
  Quote r6: Fleet 5,80,000 + Dispatch 10,000 per month, Mobilisation 2,00,000.
    annual = 590,000 x 12 = 7,080,000; increase 780,000; bps = 780,000/630 = 1238.095 -> 1238;
    year_one = 7,280,000.
  Quote r7: Fleet 5,41,250 + Dispatch 10,000 per month = 551,250 x 12 = 6,615,000; increase
    315,000; bps = 315,000/630 = 500 exactly; Mobilisation 3,85,000 -> year_one 7,000,000 exactly.
    Policy max_bps 500 and year_one_limit 7,000,000: "Exceeding either limit sets over_limit",
    so equal to the limit is NOT over. With Mobilisation 3,85,001 year_one is 7,000,001: over.
  Rounding "halves away from zero": Fleet 63,63,315/year + Dispatch 0: annual 6,363,315,
    increase 63,315, bps = 63,315/630 = 100.5 exactly -> 101 (bankers rounding would give 100).
    Fleet 62,36,685/year: increase -63,315, bps = -100.5 -> -101.
  Quote r12 (ZZ only): Fleet 4,20,000/month against ZZ current 4,00,000 x 12 = 4,800,000:
    annual 5,040,000, increase 240,000, bps = 240,000/480 = 500, year_one 5,040,000.

APPROVAL (policy p1: max_bps 500, year_one_limit 7,000,000; p0 older, p2 posted 18:00 is future)
  r4: 438 <= 500 and 6,726,000 <= 7,000,000: not over. Finance "cleared" and VP "approved" -> cleared.
  r6: 1238 > 500: over. Finance cleared + VP "approved" is NOT cleared; VP must say "exception".
  r7: exactly at both limits: not over.  Latest sign-off per officer, for the exact quote only.
  Pause: a VP chat linked to the task that begins "Pause supplier contact" sets paused until a
  later chat by the same VP on the same task replaces it.

FOLLOW-UP (due 14:30, cut-off 17:30)
  Receipt: delivered mail, from the then-owner or the lead, to the agreement desk, from task
  creation until strictly before the cut-off, body starting "HOLD lotbp4417aa / ".
  delivered <= 14:30 -> kept; after -> late; no receipt: open through 14:30, overdue after, expired
  from 17:30. next: receipt -> closed; no receipt by cut-off -> escalate; paused -> pause_contact;
  both valid approvals -> review_price; else request_hold. Reminder time = 14:30 - 15 min = 14:15.
"""
import copy
import unittest

import starter

LOT = "lotbp4417aa"
AGR = "t-agr-1"
TASK = "t-task-1"
ROOM = "t-room-1"
DESK = "desk.q1@bluepine.example"
SUPPLIER = "rhea.menon@bluepine.example"
CUTOFF = "2026-12-14T17:30+05:30"
GROUPS = ("agreement", "price", "approval", "followup", "next")

NIKHIL, SARA, OMAR, TANVI, WES, VICTOR, FIONA = (
    "t-nikhil", "t-sara", "t-omar", "t-tanvi", "t-wes", "t-victor", "t-fiona")
EMAIL = {
    NIKHIL: "nikhil.arora@twco.example", SARA: "sara.thomas@twco.example",
    OMAR: "omar.pillai@twco.example", TANVI: "tanvi.bose@twco.example",
    WES: "wes.iyer@twco.example", VICTOR: "victor.rao@twco.example", FIONA: "fiona.das@twco.example"}


def ist(clock, day=14):
    return "2026-12-%02dT%s+05:30" % (day, clock)


def staff_row(sid, name, role, org="TW"):
    return {"id": sid, "org": org, "name": name, "email": EMAIL[sid], "role": role, "active": True}


def agreement_text(fleet, desk, sender, cutoff):
    return ("Pune / Bluepine Travels / Evening shift renewal\nSchedule %s. Service for the evening shift. "
            "Signed by both parties.\nFleet | INR %s | month\nRefundable deposit | INR 1,00,000 | once\n"
            "Only offers from %s count.\nWrite to %s before %s to keep 6 buses available until "
            "2026-12-15T17:30+05:30. Only the assigned buyer or procurement lead can exercise this option. "
            "Use HOLD followed by the schedule code. This only reserves capacity. A price change requires "
            "separate signatures. A draft or delivery failure has no effect." % (LOT, fleet, sender, desk, cutoff))


def doc_agreement(did="t-agr-1", org="TW", fleet="5,00,000", desk=DESK, sender=SUPPLIER, cutoff=CUTOFF):
    return {"id": did, "org": org, "room": ROOM, "at": "2026-08-01T10:00+05:30", "kind": "agreement",
            "title": "Pune / Bluepine Travels / Evening shift renewal SIGNED", "author": NIKHIL,
            "docket": "t-file-1", "parent": None, "status": "signed", "effective": "2026-08-05T10:00+05:30",
            "text": agreement_text(fleet, desk, sender, cutoff)}


def rider(did, series, at, effective, line, status="signed", parent=AGR, org="TW"):
    text = ("Change %s. Replace earlier copies of this rider. See attached service schedule.\n%s\n"
            "One-time fit-out | INR 45,000 | once" % (series, line))
    return {"id": did, "org": org, "room": ROOM, "at": at, "kind": "amendment",
            "title": "Pune / Bluepine Travels / Evening shift renewal / Rider " + series,
            "author": NIKHIL, "docket": "t-file-1", "parent": parent, "status": status,
            "effective": effective, "text": text, "series": series}


def quote(did, rev, lines, at, effective=None, status="issued", lot=LOT, parent=AGR, access_ends=None,
          org="TW", text_lot=LOT):
    text = ("Tariff letter %s. Quoted separately. Prices exclude taxes. Service is for twelve months.\n%s"
            % (text_lot, "\n".join(lines)))
    return {"id": did, "org": org, "room": ROOM, "at": at, "kind": "quotation",
            "title": "Bluepine Travels / Renewal FINAL r%d" % rev, "author": None, "docket": "t-file-1",
            "parent": parent, "status": status, "effective": effective or at, "text": text,
            "revision": rev, "lot": lot, "access_ends": access_ends}


def mail(mid, at, sender, to, body, delivery="received", files=(), org="TW"):
    return {"id": mid, "org": org, "room": ROOM, "at": at, "thread": "th-" + mid, "sender": sender,
            "to": to, "subject": "Re: Evening shift renewal", "body": body, "delivery": delivery,
            "files": list(files)}


def hold(mid, at, sender, lot=LOT, to=DESK, delivery="delivered", verb="HOLD", org="TW"):
    return mail(mid, at, sender, to, "%s %s / Evening shift\nPlease see the attached reference." % (verb, lot),
                delivery, [], org)


def signoff(sid, at, quote_id, by, decision):
    return {"id": sid, "org": "TW", "room": ROOM, "at": at, "quote": quote_id, "by": by, "decision": decision}


def chat(cid, at, writer, text, link=TASK):
    return {"id": cid, "org": "TW", "room": ROOM, "at": at, "writer": writer, "text": text, "link": link}


def handoff(hid, at, to, status):
    return {"id": hid, "org": "TW", "room": ROOM, "at": at, "task": TASK, "to": to, "status": status}


def access(aid, at, viewer, state, org="TW", room=ROOM):
    return {"id": aid, "org": org, "room": room, "at": at, "viewer": viewer, "state": state}


M4 = ["Fleet | INR 5,40,000 | month", "Dispatch | INR 8,000 | month", "Mobilisation | INR 1,50,000 | once",
      "Optional GPS | INR 9,500 | month", "Refundable deposit | INR 1,80,000 | once"]
M5 = ["Fleet | INR 66,00,000 | year", "Dispatch | INR 6,000 | month", "Mobilisation | INR 1,00,000 | once",
      "Optional GPS | INR 9,500 | month", "Refundable deposit | INR 1,80,000 | once"]


def base():
    """Fresh invented world: agreement, riders, quote r3 and r4 (two mails), policies, no approvals."""
    return {
        "access": [access("t-acc-sara", "2026-12-07T18:00+05:30", SARA, "grant"),
                   access("t-acc-omar", "2026-12-07T18:00+05:30", OMAR, "grant"),
                   access("t-acc-tanvi", "2026-12-07T18:00+05:30", TANVI, "grant"),
                   access("t-acc-tanvi-x", ist("12:00"), TANVI, "revoke"),
                   access("t-acc-wes-elsewhere", "2026-12-07T18:00+05:30", WES, "grant", room="t-room-9")],
        "chat": [chat("t-chat-noise", ist("10:00"), SARA, "Approved. Go ahead with the price.")],
        "documents": [
            doc_agreement(),
            rider("t-rid-b1", "B", "2026-12-12T09:00+05:30", "2026-12-12T10:00+05:30", "Standby vehicles | INR 40,000 | month"),
            rider("t-rid-b2", "B", "2026-12-12T04:00+00:00", "2026-12-12T12:00+05:30", "Standby vehicles | INR 30,000 | month"),
            rider("t-rid-b3", "B", "2026-12-13T10:00+05:30", "2027-01-01T00:00+05:30", "Standby vehicles | INR 80,000 | month"),
            rider("t-rid-c1", "C", "2026-12-11T14:00+00:00", "2026-12-12T00:00+05:30", "Service credit | INR 5,000 | month"),
            rider("t-rid-d1", "D", ist("09:00", 13), ist("09:00", 13), "Standby vehicles | INR 99,000 | month", status="draft"),
            quote("t-q3", 3, ["Fleet | INR 6,00,000 | month", "Dispatch | INR 8,000 | month",
                              "Mobilisation | INR 0 | once"], ist("10:00")),
            quote("t-q4", 4, M4, ist("10:55")),
        ],
        "handoffs": [],
        "mail": [
            mail("t-mail-origin", "2026-12-11T10:20+05:30", SUPPLIER, EMAIL[NIKHIL],
                 "Will you reply in writing? We need a decision on %s." % LOT),
            mail("t-mail-q3", ist("10:10"), SUPPLIER, EMAIL[SARA], "Our first offer is attached.", files=["t-q3"]),
            mail("t-mail-q4a", ist("11:00"), SUPPLIER, EMAIL[SARA], "Please read the attached fee schedule.", files=["t-q4"]),
            mail("t-mail-q4b", ist("11:40"), SUPPLIER, EMAIL[SARA], "Same schedule again.", files=["t-q4"]),
        ],
        "policy": [
            {"id": "t-pol-0", "org": "TW", "room": ROOM, "at": "2026-12-08T05:10+00:00", "vp": VICTOR,
             "finance": FIONA, "max_bps": 1500, "year_one_limit": 12000000, "note": "Old delegation."},
            {"id": "t-pol-1", "org": "TW", "room": ROOM, "at": "2026-12-09T22:50+00:00", "vp": VICTOR,
             "finance": FIONA, "max_bps": 500, "year_one_limit": 7000000, "note": "Current."},
            {"id": "t-pol-2", "org": "TW", "room": ROOM, "at": ist("18:00"), "vp": VICTOR,
             "finance": FIONA, "max_bps": 100, "year_one_limit": 1, "note": "Next window."},
        ],
        "reminders": [
            {"id": "t-rem-0", "org": "TW", "room": ROOM, "at": "2026-12-12T10:00+05:30", "task": TASK,
             "owner": NIKHIL, "due": ist("14:15", 13), "status": "closed"},
            {"id": "t-rem-1", "org": "TW", "room": ROOM, "at": "2026-12-13T10:00+05:30", "task": TASK,
             "owner": NIKHIL, "due": ist("14:15"), "status": "open"},
        ],
        "signoffs": [],
        "staff": [staff_row(NIKHIL, "Nikhil Arora", "buyer"), staff_row(SARA, "Sara Thomas", "lead"),
                  staff_row(OMAR, "Omar Pillai", "buyer"), staff_row(TANVI, "Tanvi Bose", "analyst"),
                  staff_row(WES, "Wes Iyer", "analyst"), staff_row(VICTOR, "Victor Rao", "vp"),
                  staff_row(FIONA, "Fiona Das", "finance")],
        "tasks": [{"id": TASK, "org": "TW", "room": ROOM, "at": "2026-12-12T09:00+05:30", "source": AGR,
                   "origin": "t-mail-origin", "owner": NIKHIL, "due": ist("14:30"),
                   "title": "Confirm bus reservation with Bluepine",
                   "summary": "I promised to send the reservation request to the supplier desk by the due time."}],
    }


def approved(world):
    """Finance cleared (12:00) and VP approved (12:10) on r4. An older finance 'hold' must lose."""
    world["signoffs"] += [
        signoff("t-so-fin-hold", ist("11:30"), "t-q4", FIONA, "hold"),
        signoff("t-so-fin-ok", ist("12:00"), "t-q4", FIONA, "cleared"),
        signoff("t-so-vp-ok", ist("12:10"), "t-q4", VICTOR, "approved"),
        signoff("t-so-other-quote", ist("12:15"), "t-q3", VICTOR, "exception"),
    ]
    return world


def ask(world, viewer, clock, task=TASK, org="TW", day=14):
    tables = {name: copy.deepcopy(world[name]) for name in starter.TABLES}
    context = starter.prepare(tables)
    question = {"id": "t-ask", "org": org, "viewer": viewer, "task": task, "at": ist(clock, day),
                "text": "Has anyone secured the buses? What changed, and what should we do now?"}
    result = dict(starter.answer(question, context))
    result.pop("q", None)
    if result.get("agreement"):
        result["agreement"] = dict(result["agreement"], riders=sorted(result["agreement"]["riders"]))
    return result


NULLS = {name: None for name in GROUPS}


def expected_happy():
    return {
        "agreement": {"source": AGR, "riders": ["t-rid-b2", "t-rid-c1"], "lot": LOT, "desk": DESK,
                      "cutoff": CUTOFF, "original": 6000000, "current": 6300000},
        "price": {"quote": "t-q4", "letter": "t-mail-q4b", "annual": 6576000, "increase": 276000,
                  "bps": 438, "year_one": 6726000},
        "approval": {"instruction": None, "paused": False, "policy": "t-pol-1", "vp": "t-so-vp-ok",
                     "finance": "t-so-fin-ok", "over_limit": False, "cleared": True},
        "followup": {"owner": NIKHIL, "handoff": None, "due": ist("14:30"), "state": "open", "receipt": None},
        "next": {"action": "review_price", "reminder": "keep", "ring": ist("14:15"), "ledger": "t-rem-1"},
    }


class HappyPath(unittest.TestCase):
    def test_1_lead_gets_hand_computed_answer(self):
        self.assertEqual(ask(approved(base()), SARA, "13:00"), expected_happy())

    def test_2_other_person_same_org_same_time_gets_same_business_answer(self):
        w = approved(base())
        self.assertEqual(ask(w, OMAR, "13:00"), ask(w, SARA, "13:00"))
        self.assertEqual(ask(w, OMAR, "13:00"), expected_happy())

    def test_bps_half_rounds_away_from_zero(self):
        up = base()
        up["documents"].append(quote("t-qup", 9, ["Fleet | INR 63,63,315 | year", "Dispatch | INR 0 | month",
                                                  "Mobilisation | INR 0 | once"], ist("11:50")))
        up["mail"].append(mail("t-mail-qup", ist("11:50"), SUPPLIER, EMAIL[SARA], "New.", files=["t-qup"]))
        price = ask(up, SARA, "13:00")["price"]
        self.assertEqual((price["annual"], price["increase"], price["bps"], price["year_one"]),
                         (6363315, 63315, 101, 6363315))
        down = base()
        down["documents"].append(quote("t-qdn", 9, ["Fleet | INR 62,36,685 | year", "Dispatch | INR 0 | month",
                                                    "Mobilisation | INR 0 | once"], ist("11:50")))
        down["mail"].append(mail("t-mail-qdn", ist("11:50"), SUPPLIER, EMAIL[SARA], "New.", files=["t-qdn"]))
        price = ask(down, SARA, "13:00")["price"]
        self.assertEqual((price["annual"], price["increase"], price["bps"]), (6236685, -63315, -101))


class Access(unittest.TestCase):
    def test_3_revoked_and_no_access_viewers_get_all_null(self):
        w = approved(base())
        self.assertEqual(ask(w, TANVI, "13:00"), NULLS)     # revoked at 12:00
        self.assertEqual(ask(w, WES, "13:00"), NULLS)       # no row in this room (grant is elsewhere)
        self.assertEqual(ask(w, "t-nobody", "13:00"), NULLS)  # unknown viewer

    def test_3b_access_before_revoke_works_and_regrant_restores_it(self):
        w = approved(base())
        self.assertEqual(ask(w, TANVI, "11:30")["agreement"]["original"], 6000000)
        w["access"].append(access("t-acc-tanvi-y", ist("14:00"), TANVI, "grant"))
        self.assertEqual(ask(w, TANVI, "13:00"), NULLS)
        self.assertEqual(ask(w, TANVI, "14:30")["agreement"]["original"], 6000000)

    def test_unknown_task_gives_all_null(self):
        self.assertEqual(ask(base(), SARA, "13:00", task="t-task-404"), NULLS)


class Riders(unittest.TestCase):
    def test_4_draft_and_future_effective_riders_are_ignored(self):
        w = base()
        w["documents"] = [d for d in w["documents"] if d["id"] not in ("t-rid-b1", "t-rid-b2", "t-rid-c1")]
        agreement = ask(w, SARA, "13:00")["agreement"]
        # only the draft (D) and future-effective (B, 2027) riders remain: nothing in effect
        self.assertEqual(agreement["riders"], [])
        self.assertEqual((agreement["original"], agreement["current"]), (6000000, 6000000))

    def test_4b_later_recorded_instant_wins_across_offsets(self):
        agreement = ask(base(), SARA, "13:00")["agreement"]
        self.assertEqual(agreement["riders"], ["t-rid-b2", "t-rid-c1"])
        self.assertEqual(agreement["current"], 6300000)


class QuoteChoice(unittest.TestCase):
    def test_5a_lookalike_sender_does_not_change_price(self):
        w = approved(base())
        w["documents"].append(quote("t-q9", 9, ["Fleet | INR 9,00,000 | month", "Dispatch | INR 0 | month",
                                                "Mobilisation | INR 0 | once"], ist("11:25")))
        w["mail"].append(mail("t-mail-q9", ist("11:30"), "rhea.menon@bluepine-travels.example",
                              EMAIL[SARA], "Updated offer.", files=["t-q9"]))
        self.assertEqual(ask(w, SARA, "13:00"), expected_happy())

    def test_5b_wrong_lot_draft_unsent_and_foreign_parent_quotes_are_ineligible(self):
        w = approved(base())
        fleet = ["Fleet | INR 9,00,000 | month", "Dispatch | INR 0 | month", "Mobilisation | INR 0 | once"]
        w["documents"] += [
            quote("t-q8", 8, fleet, ist("11:20"), lot=LOT + "-B"),                 # typed lot is another lot
            quote("t-q7", 7, fleet, ist("11:20"), status="draft"),                 # not issued
            quote("t-q6", 6, fleet, ist("11:20")),                                 # only in a draft mail
            quote("t-q10", 10, fleet, ist("11:20")),                               # in no mail at all
            quote("t-q11", 11, fleet, ist("11:20"), parent="t-agr-other"),         # another contract
        ]
        w["mail"] += [
            mail("t-mail-q8", ist("11:21"), SUPPLIER, EMAIL[SARA], "Offer.", files=["t-q8"]),
            mail("t-mail-q7", ist("11:21"), SUPPLIER, EMAIL[SARA], "Offer.", files=["t-q7"]),
            mail("t-mail-q6", ist("11:21"), SUPPLIER, EMAIL[SARA], "Offer.", delivery="draft", files=["t-q6"]),
            mail("t-mail-q11", ist("11:21"), SUPPLIER, EMAIL[SARA], "Offer.", files=["t-q11"]),
        ]
        self.assertEqual(ask(w, SARA, "13:00"), expected_happy())

    def test_5c_higher_revision_from_real_supplier_wins(self):
        w = base()
        w["documents"].append(quote("t-q5", 5, M5, ist("12:00")))
        w["mail"].append(mail("t-mail-q5", ist("12:00"), SUPPLIER, EMAIL[SARA], "Revised.", files=["t-q5"]))
        result = ask(w, SARA, "13:00")
        self.assertEqual(result["price"], {"quote": "t-q5", "letter": "t-mail-q5", "annual": 6672000,
                                           "increase": 372000, "bps": 590, "year_one": 6772000})
        self.assertTrue(result["approval"]["over_limit"])  # 590 > 500
        self.assertFalse(result["approval"]["cleared"])

    def test_5d_quote_is_blocked_from_its_access_end_instant(self):
        w = base()
        w["documents"].append(quote("t-q5", 5, M5, ist("11:50"), access_ends=ist("12:30")))
        w["mail"].append(mail("t-mail-q5", ist("11:50"), SUPPLIER, EMAIL[SARA], "Revised.", files=["t-q5"]))
        self.assertEqual(ask(w, SARA, "12:29")["price"]["quote"], "t-q5")
        self.assertEqual(ask(w, SARA, "12:30")["price"]["quote"], "t-q4")   # end time is exclusive
        self.assertEqual(ask(w, SARA, "13:00")["price"]["quote"], "t-q4")


class TimeVisibility(unittest.TestCase):
    def world(self):
        w = approved(base())
        w["documents"] += [quote("t-q5", 5, M5, ist("13:30")),
                           rider("t-rid-b4", "B", ist("13:20"), ist("13:20"), "Standby vehicles | INR 50,000 | month")]
        w["mail"].append(mail("t-mail-q5", ist("13:30"), SUPPLIER, EMAIL[SARA], "Revised.", files=["t-q5"]))
        return w

    def test_6a_records_after_question_time_are_invisible(self):
        self.assertEqual(ask(self.world(), SARA, "13:00"), expected_happy())
        self.assertEqual(ask(self.world(), SARA, "13:19"), expected_happy())

    def test_6b_rider_visible_at_its_own_instant_quote_not_yet(self):
        result = ask(self.world(), SARA, "13:29")
        self.assertEqual(result["agreement"]["riders"], ["t-rid-b4", "t-rid-c1"])
        self.assertEqual(result["agreement"]["current"], 6540000)
        self.assertEqual(result["price"]["quote"], "t-q4")
        self.assertEqual(result["price"]["increase"], 6576000 - 6540000)  # 36,000

    def test_6c_start_instant_is_inclusive_and_later_question_sees_everything(self):
        for clock in ("13:30", "14:00"):
            result = ask(self.world(), SARA, clock)
            self.assertEqual(result["price"], {"quote": "t-q5", "letter": "t-mail-q5", "annual": 6672000,
                                               "increase": 132000, "bps": 202, "year_one": 6772000})
            self.assertEqual(result["agreement"]["current"], 6540000)
            # approvals were given on r4 only, so r5 has none
            self.assertEqual(result["approval"], {"instruction": None, "paused": False, "policy": "t-pol-1",
                                                  "vp": None, "finance": None, "over_limit": False,
                                                  "cleared": False})
            self.assertEqual(result["next"]["action"], "request_hold")


class Approval(unittest.TestCase):
    def over_limit_world(self):
        w = approved(base())
        w["documents"].append(quote("t-q6", 6, ["Fleet | INR 5,80,000 | month", "Dispatch | INR 10,000 | month",
                                                "Mobilisation | INR 2,00,000 | once"], ist("11:50")))
        w["mail"].append(mail("t-mail-q6", ist("11:50"), SUPPLIER, EMAIL[SARA], "Higher.", files=["t-q6"]))
        w["signoffs"] += [signoff("t-so6-vp-appr", ist("12:20"), "t-q6", VICTOR, "approved"),
                          signoff("t-so6-fin", ist("12:30"), "t-q6", FIONA, "cleared"),
                          signoff("t-so6-vp-exc", ist("12:40"), "t-q6", VICTOR, "exception")]
        return w

    def test_7a_within_limits_cleared_by_both_roles(self):
        self.assertEqual(ask(approved(base()), SARA, "13:00")["approval"],
                         expected_happy()["approval"])

    def test_7b_one_vote_is_not_enough(self):
        w = base()
        w["signoffs"].append(signoff("t-so-vp-only", ist("12:10"), "t-q4", VICTOR, "approved"))
        approval = ask(w, SARA, "13:00")["approval"]
        self.assertEqual((approval["vp"], approval["finance"], approval["cleared"]), ("t-so-vp-only", None, False))
        self.assertEqual(ask(w, SARA, "13:00")["next"]["action"], "request_hold")
        w["signoffs"].append(signoff("t-so-fin-hold", ist("12:20"), "t-q4", FIONA, "hold"))
        approval = ask(w, SARA, "13:00")["approval"]
        self.assertEqual((approval["finance"], approval["cleared"]), ("t-so-fin-hold", False))  # finance must say cleared

    def test_7c_over_limit_needs_vp_exception(self):
        w = self.over_limit_world()
        price = ask(w, SARA, "12:25")["price"]
        self.assertEqual((price["quote"], price["annual"], price["increase"], price["bps"], price["year_one"]),
                         ("t-q6", 7080000, 780000, 1238, 7280000))
        a = ask(w, SARA, "12:25")["approval"]       # only a VP "approved" so far; r4 sign-offs do not carry over
        self.assertEqual((a["over_limit"], a["vp"], a["finance"], a["cleared"]), (True, "t-so6-vp-appr", None, False))
        a = ask(w, SARA, "12:35")["approval"]       # finance cleared, VP only approved: not enough above a limit
        self.assertEqual((a["vp"], a["finance"], a["cleared"]), ("t-so6-vp-appr", "t-so6-fin", False))
        result = ask(w, SARA, "13:00")              # VP exception is the VP's latest sign-off
        self.assertEqual((result["approval"]["vp"], result["approval"]["cleared"]), ("t-so6-vp-exc", True))
        self.assertEqual(result["next"]["action"], "review_price")

    def test_7d_limits_are_exceeded_not_reached(self):
        for mobilisation, over in (("3,85,000", False), ("3,85,001", True)):
            w = approved(base())
            w["documents"].append(quote("t-q7", 7, ["Fleet | INR 5,41,250 | month", "Dispatch | INR 10,000 | month",
                                                    "Mobilisation | INR %s | once" % mobilisation], ist("11:50")))
            w["mail"].append(mail("t-mail-q7", ist("11:50"), SUPPLIER, EMAIL[SARA], "Offer.", files=["t-q7"]))
            result = ask(w, SARA, "13:00")
            self.assertEqual((result["price"]["increase"], result["price"]["bps"]), (315000, 500))
            self.assertEqual(result["price"]["year_one"], 6615000 + (385000 if not over else 385001))
            self.assertEqual(result["approval"]["over_limit"], over, mobilisation)

    def test_7e_pause_then_later_instruction_replaces_it(self):
        w = approved(base())
        w["chat"] += [
            chat("t-chat-p1", ist("12:00"), VICTOR, "Pause supplier contact for now."),
            chat("t-chat-other-task", ist("12:05"), VICTOR, "Approved, go.", link="t-task-9"),
            chat("t-chat-sara", ist("12:10"), SARA, "Resume please."),
            chat("t-chat-r1", ist("12:45"), VICTOR, "Resume. Go ahead with the review."),
            chat("t-chat-p2", ist("13:10"), VICTOR, "Please pause supplier contact."),   # does not begin with the phrase
            chat("t-chat-p3", ist("13:30"), VICTOR, "Pause supplier contact until Friday."),
        ]
        a = ask(w, SARA, "12:30")
        self.assertEqual((a["approval"]["instruction"], a["approval"]["paused"]), ("t-chat-p1", True))
        self.assertEqual(a["next"]["action"], "pause_contact")
        a = ask(w, SARA, "13:00")
        self.assertEqual((a["approval"]["instruction"], a["approval"]["paused"]), ("t-chat-r1", False))
        self.assertEqual(a["next"]["action"], "review_price")
        a = ask(w, SARA, "13:20")
        self.assertEqual((a["approval"]["instruction"], a["approval"]["paused"]), ("t-chat-p2", False))
        a = ask(w, SARA, "13:35")
        self.assertEqual((a["approval"]["instruction"], a["approval"]["paused"]), ("t-chat-p3", True))
        self.assertEqual(a["approval"]["cleared"], True)   # chat never changes the sign-offs
        self.assertEqual(ask(w, SARA, "11:00")["approval"]["instruction"], None)


class Followup(unittest.TestCase):
    def test_8a_hold_before_due_is_kept_and_closes(self):
        w = base()
        w["mail"].append(hold("t-hold-1", ist("14:00"), EMAIL[NIKHIL]))
        result = ask(w, SARA, "14:05")
        self.assertEqual(result["followup"], {"owner": NIKHIL, "handoff": None, "due": ist("14:30"),
                                              "state": "kept", "receipt": "t-hold-1"})
        self.assertEqual(result["next"], {"action": "closed", "reminder": "cancel", "ring": None,
                                          "ledger": "t-rem-1"})

    def test_8b_hold_after_due_is_late(self):
        w = base()
        w["mail"].append(hold("t-hold-1", ist("14:45"), EMAIL[NIKHIL]))
        self.assertEqual(ask(w, SARA, "14:40")["followup"]["state"], "overdue")   # not yet delivered
        result = ask(w, SARA, "15:00")
        self.assertEqual((result["followup"]["state"], result["followup"]["receipt"]), ("late", "t-hold-1"))
        self.assertEqual(result["next"]["action"], "closed")

    def test_8c_open_then_overdue_then_expired_without_receipt(self):
        w = base()
        a = ask(w, SARA, "14:00")
        self.assertEqual(a["followup"]["state"], "open")
        self.assertEqual(a["next"], {"action": "request_hold", "reminder": "keep", "ring": ist("14:15"),
                                     "ledger": "t-rem-1"})
        a = ask(w, SARA, "15:00")
        self.assertEqual(a["followup"]["state"], "overdue")
        self.assertEqual((a["next"]["action"], a["next"]["ring"]), ("request_hold", ist("14:15")))
        a = ask(w, SARA, "17:45")
        self.assertEqual((a["followup"]["state"], a["followup"]["receipt"]), ("expired", None))
        self.assertEqual(a["next"], {"action": "escalate", "reminder": "cancel", "ring": None,
                                     "ledger": "t-rem-1"})

    def test_8d_hold_at_or_after_cutoff_does_not_count(self):
        w = base()
        w["mail"].append(hold("t-hold-late", ist("17:30"), EMAIL[NIKHIL]))     # cut-off is exclusive
        a = ask(w, SARA, "17:45")
        self.assertEqual((a["followup"]["state"], a["followup"]["receipt"], a["next"]["action"]),
                         ("expired", None, "escalate"))

    def test_8e_invalid_holds_do_not_count_and_first_valid_delivery_wins(self):
        w = base()
        w["mail"] += [
            hold("t-d-omar", ist("10:00"), EMAIL[OMAR]),                          # not the owner or lead
            hold("t-d-tanvi", ist("10:01"), EMAIL[TANVI]),
            hold("t-d-bounce", ist("10:02"), EMAIL[NIKHIL], delivery="bounced"),
            hold("t-d-draft", ist("10:03"), EMAIL[NIKHIL], delivery="draft"),
            hold("t-d-desk", ist("10:04"), EMAIL[NIKHIL], to="desk.other@bluepine.example"),
            hold("t-d-lot", ist("10:05"), EMAIL[NIKHIL], lot=LOT + "-B"),
            hold("t-d-verb", ist("10:06"), EMAIL[NIKHIL], verb="STATUS"),
            hold("t-d-early", "2026-12-11T10:00+05:30", EMAIL[NIKHIL]),             # before the task existed
            hold("t-d-supplier", ist("10:07"), SUPPLIER),
        ]
        self.assertEqual(ask(w, SARA, "14:00")["followup"],
                         {"owner": NIKHIL, "handoff": None, "due": ist("14:30"), "state": "open", "receipt": None})
        w["mail"] += [hold("t-hold-z", ist("13:10"), EMAIL[NIKHIL]),
                      hold("t-hold-a", ist("13:50"), EMAIL[SARA])]             # lead counts too, but later
        f = ask(w, SARA, "14:00")["followup"]
        self.assertEqual((f["state"], f["receipt"], f["owner"]), ("kept", "t-hold-z", NIKHIL))

    def test_8f_proposed_handoff_changes_nothing_accepted_one_does(self):
        w = base()
        w["handoffs"] += [handoff("t-ho-prop", ist("12:30"), OMAR, "proposed")]
        f = ask(w, SARA, "13:00")["followup"]
        self.assertEqual((f["owner"], f["handoff"]), (NIKHIL, None))
        w["handoffs"] += [handoff("t-ho-acc", ist("12:45"), OMAR, "accepted"),
                          handoff("t-ho-prop2", ist("12:50"), TANVI, "proposed")]
        a = ask(w, SARA, "13:00")
        self.assertEqual((a["followup"]["owner"], a["followup"]["handoff"]), (OMAR, "t-ho-acc"))
        self.assertEqual(a["next"], {"action": "request_hold", "reminder": "replace", "ring": ist("14:15"),
                                     "ledger": "t-rem-1"})
        w["handoffs"].append(handoff("t-ho-acc2", ist("13:30"), SARA, "accepted"))
        a = ask(w, SARA, "13:45")
        self.assertEqual((a["followup"]["owner"], a["followup"]["handoff"]), (SARA, "t-ho-acc2"))

    def test_8g_hold_counts_only_from_the_owner_at_the_time_it_was_sent(self):
        w = base()
        w["handoffs"].append(handoff("t-ho-acc", ist("12:45"), OMAR, "accepted"))
        w["mail"].append(hold("t-hold-nik-after", ist("13:00"), EMAIL[NIKHIL]))   # Nikhil is no longer owner
        f = ask(w, SARA, "13:10")["followup"]
        self.assertEqual((f["state"], f["receipt"], f["owner"]), ("open", None, OMAR))
        w["mail"].append(hold("t-hold-omar", ist("13:05"), EMAIL[OMAR]))          # then-owner
        f = ask(w, SARA, "13:10")["followup"]
        self.assertEqual((f["state"], f["receipt"], f["owner"], f["handoff"]), ("kept", "t-hold-omar", OMAR, "t-ho-acc"))
        w2 = base()
        w2["handoffs"].append(handoff("t-ho-acc", ist("12:45"), OMAR, "accepted"))
        w2["mail"].append(hold("t-hold-nik-before", ist("12:00"), EMAIL[NIKHIL]))  # sent while Nikhil owned it
        f = ask(w2, SARA, "13:10")["followup"]
        self.assertEqual((f["state"], f["receipt"], f["owner"]), ("kept", "t-hold-nik-before", OMAR))


class OtherOrganisation(unittest.TestCase):
    def zz_records(self, w):
        """Same room, task, staff ids, lot and addresses, but belonging to org ZZ."""
        w["access"].append(access("zz-acc-sara", "2026-12-07T18:00+05:30", SARA, "grant", org="ZZ"))
        w["staff"] += [staff_row(NIKHIL, "Nikhil Arora", "buyer", org="ZZ"), staff_row(SARA, "Sara Thomas", "lead", org="ZZ")]
        w["tasks"].append({"id": TASK, "org": "ZZ", "room": ROOM, "at": "2026-12-12T09:00+05:30", "source": "zz-agr-1",
                           "origin": "zz-mail-origin", "owner": NIKHIL, "due": ist("14:30"), "title": "Confirm",
                           "summary": "Promise."})
        w["documents"] += [
            doc_agreement("zz-agr-1", org="ZZ", fleet="4,00,000", desk="desk.zz@zzbus.example",
                          sender="zed.k@zzbus.example", cutoff="2026-12-14T17:00+05:30"),
            quote("zz-q12", 12, ["Fleet | INR 4,20,000 | month", "Dispatch | INR 0 | month",
                                 "Mobilisation | INR 0 | once"], ist("11:00"), parent="zz-agr-1", org="ZZ"),
            # a leak attempt: ZZ quote pointing at the TW contract, sent from the TW supplier address
            quote("zz-q20", 20, ["Fleet | INR 1,00,000 | month", "Dispatch | INR 0 | month",
                                 "Mobilisation | INR 0 | once"], ist("11:30"), org="ZZ"),
            rider("zz-rid-b9", "B", ist("09:00", 13), ist("09:00", 13), "Standby vehicles | INR 1,00,000 | month", org="ZZ"),
        ]
        w["mail"] += [
            mail("zz-mail-q12", ist("11:05"), "zed.k@zzbus.example", EMAIL[SARA], "Offer.", files=["zz-q12"], org="ZZ"),
            mail("zz-mail-q20", ist("11:35"), SUPPLIER, EMAIL[SARA], "Offer.", files=["zz-q20"], org="ZZ"),
            hold("zz-hold-tw-desk", ist("12:00"), EMAIL[NIKHIL], org="ZZ"),            # to the TW desk address
            hold("zz-hold-own", ist("12:05"), EMAIL[NIKHIL], to="desk.zz@zzbus.example", org="ZZ"),
        ]
        w["signoffs"].append(dict(signoff("zz-so-1", ist("12:00"), "t-q4", VICTOR, "exception"), org="ZZ"))
        w["chat"].append(dict(chat("zz-chat-pause", ist("12:30"), VICTOR, "Pause supplier contact."), org="ZZ"))
        w["reminders"].append({"id": "zz-rem-9", "org": "ZZ", "room": ROOM, "at": ist("12:40"), "task": TASK,
                               "owner": OMAR, "due": ist("14:15"), "status": "closed"})
        w["handoffs"].append(dict(handoff("zz-ho-1", ist("12:10"), OMAR, "accepted"), org="ZZ"))
        return w

    def test_9a_zz_records_do_not_leak_into_a_tw_answer(self):
        clean = ask(approved(base()), SARA, "13:00")
        polluted = ask(self.zz_records(approved(base())), SARA, "13:00")
        self.assertEqual(polluted, clean)
        self.assertEqual(polluted, expected_happy())

    def test_9b_zz_viewer_gets_zz_own_answer_only(self):
        result = ask(self.zz_records(approved(base())), SARA, "13:00", org="ZZ")
        self.assertEqual(result["agreement"], {"source": "zz-agr-1", "riders": [], "lot": LOT,
                                               "desk": "desk.zz@zzbus.example", "cutoff": ist("17:00"),
                                               "original": 4800000, "current": 4800000})
        self.assertEqual(result["price"], {"quote": "zz-q12", "letter": "zz-mail-q12", "annual": 5040000,
                                           "increase": 240000, "bps": 500, "year_one": 5040000})
        self.assertEqual(result["followup"]["owner"], OMAR)      # ZZ's own accepted handoff
        self.assertEqual((result["followup"]["state"], result["followup"]["receipt"]), ("kept", "zz-hold-own"))

    def test_9c_org_without_grant_cannot_read_a_tw_task(self):
        w = approved(base())
        self.assertEqual(ask(w, SARA, "13:00", org="ZZ"), NULLS)   # no ZZ task or grant exists


class UnreadablePrice(unittest.TestCase):
    def world(self, lines):
        w = base()
        w["documents"] = [d for d in w["documents"] if d["id"] != "t-q3"]
        w["mail"] = [m for m in w["mail"] if m["id"] != "t-mail-q3"]
        for d in w["documents"]:
            if d["id"] == "t-q4":
                d["text"] = "Tariff letter %s. Quoted separately.\n%s" % (LOT, "\n".join(lines))
        return w

    def test_10a_reworded_fleet_line_gives_null_price_not_a_guess(self):
        result = ask(self.world(["Fleet charge: five lakh forty thousand monthly", "Dispatch | INR 8,000 | month",
                                 "Mobilisation | INR 1,50,000 | once"]), SARA, "13:00")
        self.assertIsNone(result["price"])
        self.assertEqual(result["agreement"]["current"], 6300000)    # the rest of the answer survives

    def test_10b_missing_fleet_line_gives_null_price(self):
        result = ask(self.world(["Dispatch | INR 8,000 | month", "Mobilisation | INR 1,50,000 | once"]), SARA, "13:00")
        self.assertIsNone(result["price"])

    def test_10c_harmless_rewording_still_reads_exactly(self):
        result = ask(self.world(["Fleet | INR 5,40,000.00 | per month", "Dispatch | INR 8,000 | month",
                                 "Mobilisation | INR 1,50,000 | once"]), SARA, "13:00")
        self.assertEqual((result["price"]["annual"], result["price"]["increase"], result["price"]["bps"],
                          result["price"]["year_one"]), (6576000, 276000, 438, 6726000))


if __name__ == "__main__":
    unittest.main()
