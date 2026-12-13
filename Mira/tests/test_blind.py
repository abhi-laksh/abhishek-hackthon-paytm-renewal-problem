"""Blind end-to-end tests: riders who are NOT Mira, on an invented world.

Source of truth: zip-file/Mira/GUIDE.md only. Every expected answer below was
worked by hand from the GUIDE, not from the entry's code. All times are Monday
14 Dec 2026, India time (+05:30). Start times inclusive; end / forgot /
access_ends exclusive (GUIDE "Time matters"). Question time is called q.

Base world. Kabir Rao (ST-K) has alias al-k (kabir.rao@tamarind.example, from
1 Dec, open ended). Ticket desk mail m-k1 "Pass 3 | Board tripK1 | 2026-12-14"
(sent 08:30, received 08:31) went to that address. Sheet sh-k1 (rev 2, R201,
gate 5, 08:40) and marshal mr-k1 (rev 1, gate 5, 08:41) agree. Note n-k1 starts
08:00. Ask at 09:00.

1. Happy path. identity: one active alias row matches -> {ST-K, al-k}.
   passage: sender tickets@tamarind.example, sent/received <= q, address owned
   by Kabir at send time -> {m-k1, al-k, tripK1}. decision: sheet and marshal
   both gate 5 -> {R201, 5, sh-k1, mr-k1}. note: n-k1 text, source n-k1.
2. "Match ... case-insensitive address": KABIR.Rao@Tamarind.Example gives the
   same answer. Surrounding spaces are not in the GUIDE; tested separately as a
   robustness extra.
3. "Use staff as the employee key" (names prove nothing): two active "Anya Iyer"
   are told apart only by login alias. "If no single active alias row matches,
   all four result groups must be null": unknown login; alias with end == q
   (exclusive, no match); alias with start > q; inactive staff; two rows on one
   address for two people; two overlapping rows for one person. Start == q
   matches (inclusive). Address handover at exactly 09:00: old row ended, new
   row starts, so only the new one is active.
4. "Resolve the recipient address at the sent time. Only a unique match to this
   same employee counts." shared.desk@ belonged to Dev Menon until 08:50
   (exclusive) and to Anya Iyer from 08:50. A pass sent 08:30 is Dev's (alias
   al-shared-dev), Anya gets null passage, so decision and note are null too.
   A pass sent exactly 08:50 is Anya's (start inclusive, Dev's end exclusive).
5. "Read emails from tickets@tamarind.example only"; "The first line must read
   Pass N | Board TRIP | 2026-12-14". tickets@tamarind-ops.example is a
   look-alike, a pass line after "> " on a later line is a quote, a pass line
   from a colleague is not the desk, a pass for 2026-12-15 is not today's.
6. "Both sent and received times must be at or before the question." A mail
   received 09:10 (given in UTC as 03:40+00:00) is invisible at 09:00 and wins
   at 09:10. Received == q is visible. Sent after q is invisible.
7. "Highest numeric pass number wins. Break ties by latest sent time." 12 beats
   9 (numeric, not text order). Two 12s: later sent wins. A Cancel at the top:
   passage keeps proof (mail, alias) with trip null; decision and note null.
   A lower-numbered Cancel loses to a higher Board.
8. decision: "A missing confirmation or disagreement means a null gate." Sheet
   gate 5, marshal gate 6 -> gate null (route and sheet still reported). No
   marshal -> null. Marshal access_ends == q is ended (exclusive) -> null;
   access_ends q+1 min -> gate 5. "Check at and access_ends before ranking": a
   higher marshal revision already ended is skipped, so rev 1 stands. A draft
   sheet or pending marshal is not approved/confirmed. Highest revision wins;
   equal revision: later posting time wins; records posted after q are unseen.
9. note: start inclusive, forgot exclusive, judged at the question's own time,
   so asking again later gives null and asking an earlier time still shows it.
   Latest eligible note (by start) wins; a forgotten newer note falls back to
   the older eligible one; other people's notes never show.
10. "Never let another organisation's data ... enter the answer." Org ZZ holds
    the same address, staff key, trip token and louder records (pass 99, gate
    9, a note). A TW rider sees only TW; a ZZ rider sees only ZZ.
11. Two riders at the same minute on different trips get different gates. Tej
    Bose (tripT, gate 2 throughout). Leela Pillai (tripL): sheet rev 2 gate 4
    posted 08:52, marshal rev 2 gate 4 posted 08:53. At 08:52 Leela's sheet (4)
    and confirmed marshal rev 1 (3) disagree -> null; at 08:53 -> 4. Tej: 2.
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import starter  # noqa: E402

DESK = "tickets@tamarind.example"
DAY = "2026-12-14"
GROUPS = ("identity", "passage", "decision", "note")


def t(hm):
    return "%sT%s+05:30" % (DAY, hm)


def staff(key, name, active=True, org="TW", rid=None):
    return {"id": rid or "rec-" + key + org, "org": org, "staff": key, "name": name, "active": active}


def alias(rid, key, email, start, end=None, org="TW"):
    return {"id": rid, "org": org, "staff": key, "email": email, "start": start, "end": end}


def mail(rid, to, sent, received, body, sender=DESK, org="TW"):
    return {"id": rid, "org": org, "sender": sender, "to": to, "sent": sent, "received": received,
            "subject": "Your shift bus", "body": body, "thread": "th-" + rid}


def board(n, trip, day=DAY):
    return "Pass %s | Board %s | %s\nHello, your shuttle is due at 9:10." % (n, trip, day)


def cancel(n):
    return "Pass %s | Cancel | %s\nPlease do not travel." % (n, DAY)


def dispatch(rid, kind, status, trip, route, gate, at, rev, access_ends=None, org="TW"):
    return {"id": rid, "org": org, "trip": trip, "route": route, "day": DAY, "at": at,
            "revision": rev, "kind": kind, "status": status, "gate": gate,
            "access_ends": access_ends, "departure": "09:10"}


def sheet(rid, trip, route, gate, at, rev=1, status="approved", org="TW"):
    return dispatch(rid, "sheet", status, trip, route, gate, at, rev, None, org)


def marshal(rid, trip, route, gate, at, rev=1, status="confirmed", access_ends=None, org="TW"):
    return dispatch(rid, "marshal", status, trip, route, gate, at, rev, access_ends, org)


def note(rid, owner, text, start, forgot=None, org="TW"):
    return {"id": rid, "org": org, "owner": owner, "text": text, "start": start, "forgot": forgot}


K_LOGIN = "kabir.rao@tamarind.example"
K_ID = {"staff": "ST-K", "alias": "al-k"}
K_PASS = {"mail": "m-k1", "alias": "al-k", "trip": "tripK1"}
K_GATE = {"route": "R201", "gate": 5, "sheet": "sh-k1", "marshal": "mr-k1"}
K_NOTE = {"source": "n-k1", "text": "Wait by the green lamp"}


def base():
    return {
        "staff": [staff("ST-K", "Kabir Rao"), staff("ST-X", "Xavi Dutt")],
        "aliases": [alias("al-k", "ST-K", K_LOGIN, "2026-12-01T00:00+05:30"),
                    alias("al-x", "ST-X", "xavi.dutt@tamarind.example", "2026-12-01T00:00+05:30")],
        "mail": [mail("m-k1", K_LOGIN, t("08:30"), t("08:31"), board(3, "tripK1"))],
        "dispatch": [sheet("sh-k1", "tripK1", "R201", 5, t("08:40"), 2),
                     marshal("mr-k1", "tripK1", "R201", 5, t("08:41"), 1)],
        "notes": [note("n-k1", "ST-K", "Wait by the green lamp", t("08:00"))],
    }


def ask(tables, login, at, org="TW", ctx=None):
    ctx = ctx if ctx is not None else starter.prepare(tables)
    question = {"id": "q-%s-%s" % (login, at), "org": org, "login": login, "at": at,
                "text": "Which gate for my shift bus?"}
    return starter.answer(question, ctx)


class BlindCase(unittest.TestCase):
    def assertSub(self, group, **expected):
        self.assertIsNotNone(group, "group is null, expected %r" % (expected,))
        for key, value in expected.items():
            self.assertEqual(group.get(key), value, "key %s in %r" % (key, group))

    def assertAllNull(self, result):
        for g in GROUPS:
            self.assertIsNone(result[g], "group %s should be null: %r" % (g, result))

    def assertKabirFull(self, result):
        self.assertEqual(result["identity"], K_ID)
        self.assertEqual(result["passage"], K_PASS)
        self.assertEqual(result["decision"], K_GATE)
        self.assertEqual(result["note"], K_NOTE)

    def assertNoTrip(self, result):
        self.assertIsNone(result["decision"])
        self.assertIsNone(result["note"])


class T01HappyPath(BlindCase):
    def test_unique_alias_valid_pass_agreeing_sheet_and_marshal(self):
        self.assertKabirFull(ask(base(), K_LOGIN, t("09:00")))


class T02LoginSpelling(BlindCase):
    def test_login_in_other_case_is_same_identity(self):
        self.assertKabirFull(ask(base(), "KABIR.Rao@Tamarind.Example", t("09:00")))

    def test_login_with_surrounding_spaces_is_same_identity(self):
        # Not stated in the GUIDE; robustness extra.
        self.assertKabirFull(ask(base(), "  kabir.rao@tamarind.example ", t("09:00")))


class T03IdentityByAliasOnly(BlindCase):
    def test_two_active_people_with_same_name_resolved_by_login(self):
        tb = base()
        tb["staff"] += [staff("ST-A1", "Anya Iyer"), staff("ST-A2", "Anya Iyer")]
        tb["aliases"] += [alias("al-a1", "ST-A1", "anya.iyer@tamarind.example", "2026-12-01T00:00+05:30"),
                          alias("al-a2", "ST-A2", "anya.iyer.2@tamarind.example", "2026-12-01T00:00+05:30")]
        tb["mail"] += [mail("m-a1", "anya.iyer@tamarind.example", t("08:30"), t("08:31"), board(4, "tripA1")),
                       mail("m-a2", "anya.iyer.2@tamarind.example", t("08:30"), t("08:31"), board(6, "tripA2"))]
        tb["dispatch"] += [sheet("sh-a1", "tripA1", "R301", 1, t("08:40")),
                           marshal("mr-a1", "tripA1", "R301", 1, t("08:41")),
                           sheet("sh-a2", "tripA2", "R302", 7, t("08:40")),
                           marshal("mr-a2", "tripA2", "R302", 7, t("08:41"))]
        r1 = ask(tb, "anya.iyer@tamarind.example", t("09:00"))
        r2 = ask(tb, "anya.iyer.2@tamarind.example", t("09:00"))
        self.assertEqual(r1["identity"], {"staff": "ST-A1", "alias": "al-a1"})
        self.assertEqual(r1["passage"], {"mail": "m-a1", "alias": "al-a1", "trip": "tripA1"})
        self.assertSub(r1["decision"], route="R301", gate=1)
        self.assertEqual(r2["identity"], {"staff": "ST-A2", "alias": "al-a2"})
        self.assertEqual(r2["passage"], {"mail": "m-a2", "alias": "al-a2", "trip": "tripA2"})
        self.assertSub(r2["decision"], route="R302", gate=7)

    def test_zero_or_two_active_aliases_gives_all_null(self):
        ghost = "ghost.one@tamarind.example"
        old = "2026-12-01T00:00+05:30"
        scenarios = {
            "unknown login": ([], "nobody.here@tamarind.example"),
            "alias ended exactly at q": ([alias("al-g", "ST-G", ghost, old, t("09:00"))], ghost),
            "alias starts after q": ([alias("al-g", "ST-G", ghost, t("09:01"))], ghost),
            "staff inactive": ([alias("al-g", "ST-G", ghost, old)], ghost),
            "two people one address": ([alias("al-g", "ST-G", ghost, old),
                                        alias("al-g2", "ST-X", ghost, old)], ghost),
            "two overlapping rows one person": ([alias("al-g", "ST-G", ghost, old),
                                                 alias("al-g2", "ST-G", ghost, t("08:00"))], ghost),
        }
        for label, (rows, login) in scenarios.items():
            with self.subTest(label):
                tb = base()
                tb["staff"].append(staff("ST-G", "Gita Nair", active=(label != "staff inactive")))
                tb["aliases"] += rows
                self.assertAllNull(ask(tb, login, t("09:00")))

    def test_alias_start_is_inclusive(self):
        tb = base()
        tb["staff"].append(staff("ST-G", "Gita Nair"))
        tb["aliases"].append(alias("al-g", "ST-G", "gita.nair@tamarind.example", t("09:00")))
        r = ask(tb, "gita.nair@tamarind.example", t("09:00"))
        self.assertEqual(r["identity"], {"staff": "ST-G", "alias": "al-g"})

    def test_handover_at_exact_minute_goes_to_new_owner(self):
        tb = base()
        tb["staff"] += [staff("ST-H1", "Hari Das"), staff("ST-H2", "Hema Roy")]
        addr = "handover.desk@tamarind.example"
        tb["aliases"] += [alias("al-h1", "ST-H1", addr, "2026-12-01T00:00+05:30", t("09:00")),
                          alias("al-h2", "ST-H2", addr, t("09:00"))]
        self.assertEqual(ask(tb, addr, t("09:00"))["identity"], {"staff": "ST-H2", "alias": "al-h2"})
        self.assertEqual(ask(tb, addr, t("08:59"))["identity"], {"staff": "ST-H1", "alias": "al-h1"})


class T04AddressReuse(BlindCase):
    def world(self, mail_sent):
        tb = base()
        tb["staff"] += [staff("ST-D", "Dev Menon"), staff("ST-A", "Anya Iyer")]
        tb["aliases"] += [
            alias("al-dev-main", "ST-D", "dev.menon@tamarind.example", "2026-12-01T00:00+05:30"),
            alias("al-shared-dev", "ST-D", "shared.desk@tamarind.example", t("08:00"), t("08:50")),
            alias("al-shared-anya", "ST-A", "shared.desk@tamarind.example", t("08:50")),
        ]
        tb["mail"].append(mail("m-shared", "shared.desk@tamarind.example", mail_sent, t("08:55"), board(5, "tripD1")))
        tb["dispatch"] += [sheet("sh-d1", "tripD1", "R401", 3, t("08:40")),
                           marshal("mr-d1", "tripD1", "R401", 3, t("08:41"))]
        return tb

    def test_pass_sent_to_previous_owner_is_not_the_new_owners(self):
        r = ask(self.world(t("08:30")), "shared.desk@tamarind.example", t("09:00"))
        self.assertEqual(r["identity"], {"staff": "ST-A", "alias": "al-shared-anya"})
        self.assertIsNone(r["passage"])
        self.assertNoTrip(r)

    def test_previous_owner_keeps_the_pass_with_the_old_alias_row(self):
        r = ask(self.world(t("08:30")), "dev.menon@tamarind.example", t("09:00"))
        self.assertEqual(r["identity"], {"staff": "ST-D", "alias": "al-dev-main"})
        self.assertEqual(r["passage"], {"mail": "m-shared", "alias": "al-shared-dev", "trip": "tripD1"})
        self.assertSub(r["decision"], route="R401", gate=3, sheet="sh-d1", marshal="mr-d1")

    def test_pass_sent_at_exact_handover_minute_is_new_owners(self):
        tb = self.world(t("08:50"))
        mine = ask(tb, "shared.desk@tamarind.example", t("09:00"))
        self.assertEqual(mine["passage"], {"mail": "m-shared", "alias": "al-shared-anya", "trip": "tripD1"})
        theirs = ask(tb, "dev.menon@tamarind.example", t("09:00"))
        self.assertIsNone(theirs["passage"])


class T05UntrustedMail(BlindCase):
    def test_lookalike_sender_quote_colleague_and_wrong_day_are_ignored(self):
        tb = base()
        tb["mail"] += [
            mail("m-fake", K_LOGIN, t("08:35"), t("08:36"), board(9, "tripFAKE"), sender="tickets@tamarind-ops.example"),
            mail("m-quote", K_LOGIN, t("08:36"), t("08:37"),
                 "Thanks, see below\n> Pass 8 | Board tripQ | %s" % DAY),
            mail("m-fwd", K_LOGIN, t("08:37"), t("08:38"),
                 "Please check the board.\n> Pass 15 | Board tripF | %s" % DAY),
            mail("m-colleague", K_LOGIN, t("08:38"), t("08:39"), board(10, "tripC"), sender="friend@tamarind.example"),
            mail("m-tomorrow", K_LOGIN, t("08:39"), t("08:40"), board(11, "tripN", day="2026-12-15")),
        ]
        self.assertKabirFull(ask(tb, K_LOGIN, t("09:00")))

    def test_only_untrusted_mail_gives_null_passage_decision_note(self):
        tb = base()
        tb["mail"] = [
            mail("m-fake", K_LOGIN, t("08:35"), t("08:36"), board(9, "tripK1"), sender="tickets@tamarind-ops.example"),
            mail("m-quote", K_LOGIN, t("08:36"), t("08:37"), "Fwd\n> " + board(8, "tripK1")),
        ]
        r = ask(tb, K_LOGIN, t("09:00"))
        self.assertEqual(r["identity"], K_ID)
        self.assertIsNone(r["passage"])
        self.assertNoTrip(r)


class T06MailTiming(BlindCase):
    def world(self):
        tb = base()
        tb["mail"].append(mail("m-k2", K_LOGIN, "2026-12-14T03:10+00:00", "2026-12-14T03:40+00:00", board(5, "tripK2")))
        tb["dispatch"] += [sheet("sh-k2", "tripK2", "R202", 8, t("08:45")),
                           marshal("mr-k2", "tripK2", "R202", 8, t("08:46"))]
        return tb

    def test_mail_received_after_question_is_ignored_then_visible_later(self):
        tb = self.world()
        ctx = starter.prepare(tb)
        early = ask(tb, K_LOGIN, t("09:00"), ctx=ctx)
        self.assertKabirFull(early)
        later = ask(tb, K_LOGIN, t("09:10"), ctx=ctx)
        self.assertEqual(later["passage"], {"mail": "m-k2", "alias": "al-k", "trip": "tripK2"})
        self.assertSub(later["decision"], route="R202", gate=8, sheet="sh-k2", marshal="mr-k2")

    def test_received_exactly_at_question_is_visible(self):
        tb = base()
        tb["mail"].append(mail("m-k3", K_LOGIN, t("08:50"), t("09:00"), board(6, "tripK1")))
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["passage"]["mail"], "m-k3")
        self.assertEqual(ask(tb, K_LOGIN, t("08:59"))["passage"]["mail"], "m-k1")

    def test_mail_sent_after_question_is_ignored(self):
        tb = base()
        tb["mail"].append(mail("m-k4", K_LOGIN, t("09:20"), t("09:20"), board(7, "tripK1")))
        self.assertEqual(ask(tb, K_LOGIN, t("09:10"))["passage"]["mail"], "m-k1")
        self.assertEqual(ask(tb, K_LOGIN, t("09:20"))["passage"]["mail"], "m-k4")


class T07PassChoice(BlindCase):
    def test_highest_numeric_pass_wins_not_text_order(self):
        tb = base()
        tb["mail"] += [mail("m-12", K_LOGIN, t("08:20"), t("08:21"), board(12, "tripP12")),
                       mail("m-9", K_LOGIN, t("08:50"), t("08:51"), board(9, "tripP9"))]
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["passage"],
                         {"mail": "m-12", "alias": "al-k", "trip": "tripP12"})

    def test_tie_on_number_broken_by_latest_sent(self):
        tb = base()
        tb["mail"] += [mail("m-12a", K_LOGIN, t("08:20"), t("08:21"), board(12, "tripP12a")),
                       mail("m-12b", K_LOGIN, t("08:25"), t("08:26"), board(12, "tripP12b"))]
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["passage"]["mail"], "m-12b")

    def test_cancel_with_highest_number_keeps_proof_and_nulls_the_rest(self):
        tb = base()
        tb["mail"].append(mail("m-c13", K_LOGIN, t("08:55"), t("08:56"), cancel(13)))
        r = ask(tb, K_LOGIN, t("09:00"))
        self.assertEqual(r["identity"], K_ID)
        self.assertEqual(r["passage"], {"mail": "m-c13", "alias": "al-k", "trip": None})
        self.assertNoTrip(r)

    def test_cancel_with_lower_number_loses_to_board(self):
        tb = base()
        tb["mail"].append(mail("m-c2", K_LOGIN, t("08:55"), t("08:56"), cancel(2)))
        self.assertKabirFull(ask(tb, K_LOGIN, t("09:00")))

    def test_cancel_wins_tie_when_sent_later(self):
        tb = base()
        tb["mail"].append(mail("m-c3", K_LOGIN, t("08:55"), t("08:56"), cancel(3)))
        r = ask(tb, K_LOGIN, t("09:00"))
        self.assertEqual(r["passage"], {"mail": "m-c3", "alias": "al-k", "trip": None})
        self.assertNoTrip(r)


class T08Decision(BlindCase):
    def test_sheet_and_marshal_disagree_gives_null_gate(self):
        tb = base()
        tb["dispatch"][1] = marshal("mr-k1", "tripK1", "R201", 6, t("08:41"))
        r = ask(tb, K_LOGIN, t("09:00"))
        self.assertEqual(r["passage"], K_PASS)
        self.assertSub(r["decision"], route="R201", gate=None, sheet="sh-k1")

    def test_missing_marshal_gives_null_gate(self):
        tb = base()
        tb["dispatch"] = [tb["dispatch"][0]]
        self.assertSub(ask(tb, K_LOGIN, t("09:00"))["decision"],
                       route="R201", gate=None, sheet="sh-k1", marshal=None)

    def test_marshal_access_end_is_exclusive(self):
        for ends, gate, mid in ((t("09:00"), None, None), (t("09:01"), 5, "mr-k1")):
            with self.subTest(access_ends=ends):
                tb = base()
                tb["dispatch"][1] = marshal("mr-k1", "tripK1", "R201", 5, t("08:41"), access_ends=ends)
                self.assertSub(ask(tb, K_LOGIN, t("09:00"))["decision"],
                               gate=gate, marshal=mid, sheet="sh-k1")

    def test_ended_higher_marshal_revision_is_skipped_before_ranking(self):
        tb = base()
        tb["dispatch"].append(marshal("mr-k2x", "tripK1", "R201", 9, t("08:45"), rev=2, access_ends=t("08:55")))
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["decision"], K_GATE)

    def test_draft_sheet_and_pending_marshal_are_ignored(self):
        tb = base()
        tb["dispatch"] += [sheet("sh-draft", "tripK1", "R201", 9, t("08:50"), 3, status="draft"),
                           marshal("mr-pend", "tripK1", "R201", 9, t("08:51"), 2, status="pending")]
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["decision"], K_GATE)

    def test_highest_revision_wins_and_other_trips_are_ignored(self):
        tb = base()
        tb["dispatch"] += [sheet("sh-k3", "tripK1", "R201", 7, t("08:50"), 3),
                           marshal("mr-k3", "tripK1", "R201", 7, t("08:51"), 2),
                           sheet("sh-other", "tripOther", "R209", 1, t("08:50"), 9),
                           marshal("mr-other", "tripOther", "R209", 1, t("08:51"), 9)]
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["decision"],
                         {"route": "R201", "gate": 7, "sheet": "sh-k3", "marshal": "mr-k3"})

    def test_equal_revision_later_posting_time_wins(self):
        tb = base()
        tb["dispatch"] += [sheet("sh-k1b", "tripK1", "R201", 6, t("08:42"), 2),
                           marshal("mr-k1b", "tripK1", "R201", 6, t("08:43"), 1)]
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["decision"],
                         {"route": "R201", "gate": 6, "sheet": "sh-k1b", "marshal": "mr-k1b"})

    def test_records_posted_after_question_are_unseen_then_seen(self):
        tb = base()
        tb["dispatch"].append(sheet("sh-k4", "tripK1", "R201", 9, t("09:05"), 3))
        ctx = starter.prepare(tb)
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"), ctx=ctx)["decision"], K_GATE)
        self.assertSub(ask(tb, K_LOGIN, t("09:05"), ctx=ctx)["decision"],
                       gate=None, sheet="sh-k4")


class T09PersonalNote(BlindCase):
    def test_note_start_inclusive(self):
        tb = base()
        tb["notes"] = [note("n-s", "ST-K", "Door two", t("09:00"))]
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["note"], {"source": "n-s", "text": "Door two"})
        self.assertIsNone(ask(tb, K_LOGIN, t("08:59"))["note"])

    def test_forgot_exclusive_and_asking_again_stays_correct(self):
        tb = base()
        tb["notes"] = [note("n-f", "ST-K", "Door two", t("08:00"), forgot=t("09:00"))]
        ctx = starter.prepare(tb)
        shown = {"source": "n-f", "text": "Door two"}
        self.assertEqual(ask(tb, K_LOGIN, t("08:59"), ctx=ctx)["note"], shown)
        self.assertIsNone(ask(tb, K_LOGIN, t("09:00"), ctx=ctx)["note"])
        self.assertIsNone(ask(tb, K_LOGIN, t("09:30"), ctx=ctx)["note"])
        self.assertIsNone(ask(tb, K_LOGIN, t("09:30"), ctx=ctx)["note"])
        self.assertEqual(ask(tb, K_LOGIN, t("08:59"), ctx=ctx)["note"], shown)

    def test_latest_eligible_note_and_fallback_when_newest_forgotten(self):
        tb = base()
        tb["notes"] = [note("n-old", "ST-K", "Old text", t("08:00")),
                       note("n-new", "ST-K", "New text", t("08:30"), forgot=t("08:45"))]
        self.assertEqual(ask(tb, K_LOGIN, t("08:40"))["note"], {"source": "n-new", "text": "New text"})
        self.assertEqual(ask(tb, K_LOGIN, t("09:00"))["note"], {"source": "n-old", "text": "Old text"})

    def test_other_peoples_notes_never_show(self):
        tb = base()
        tb["notes"] = [note("n-x", "ST-X", "Xavi only", t("08:00"))]
        r = ask(tb, K_LOGIN, t("09:00"))
        self.assertIsNone(r["note"])
        self.assertEqual(r["decision"], K_GATE)


class T10OtherOrganisation(BlindCase):
    def zz(self, ids):
        s = "" if ids == "same" else "-zz"
        return {
            "staff": [staff("ST-K", "Zed Kabir", org="ZZ", rid="rec-zz-k")],
            "aliases": [alias("al-k" + s, "ST-K", K_LOGIN, "2026-12-01T00:00+05:30", org="ZZ")],
            "mail": [mail("m-k1" + s, K_LOGIN, t("08:35"), t("08:36"), board(99, "tripK1"), org="ZZ")],
            "dispatch": [sheet("sh-k1" + s, "tripK1", "R999", 9, t("08:50"), 9, org="ZZ"),
                         marshal("mr-k1" + s, "tripK1", "R999", 9, t("08:51"), 9, org="ZZ")],
            "notes": [note("n-k1" + s, "ST-K", "ZZ secret", t("08:30"), org="ZZ")],
        }

    def merged(self, ids):
        tb, extra = base(), self.zz(ids)
        for name in tb:
            tb[name] += extra[name]
        return tb

    def check_isolation(self, ids):
        tb = self.merged(ids)
        self.assertKabirFull(ask(tb, K_LOGIN, t("09:00"), org="TW"))
        s = "" if ids == "same" else "-zz"
        r = ask(tb, K_LOGIN, t("09:00"), org="ZZ")
        self.assertEqual(r["identity"], {"staff": "ST-K", "alias": "al-k" + s})
        self.assertEqual(r["passage"], {"mail": "m-k1" + s, "alias": "al-k" + s, "trip": "tripK1"})
        self.assertEqual(r["decision"], {"route": "R999", "gate": 9, "sheet": "sh-k1" + s, "marshal": "mr-k1" + s})
        self.assertEqual(r["note"], {"source": "n-k1" + s, "text": "ZZ secret"})

    def test_same_address_staff_key_and_trip_but_distinct_record_ids(self):
        self.check_isolation("distinct")

    def test_stress_record_ids_also_identical_across_organisations(self):
        self.check_isolation("same")


class T11TwoRidersSameMinute(BlindCase):
    T_LOGIN = "tej.bose@tamarind.example"
    L_LOGIN = "leela.pillai@tamarind.example"

    def world(self):
        tb = base()
        tb["staff"] += [staff("ST-T", "Tej Bose"), staff("ST-L", "Leela Pillai")]
        tb["aliases"] += [alias("al-t", "ST-T", self.T_LOGIN, "2026-12-01T00:00+05:30"),
                          alias("al-l", "ST-L", self.L_LOGIN, "2026-12-01T00:00+05:30")]
        tb["mail"] += [mail("m-t", self.T_LOGIN, t("08:30"), t("08:31"), board(2, "tripT")),
                       mail("m-l", self.L_LOGIN, t("08:30"), t("08:31"), board(2, "tripL"))]
        tb["dispatch"] += [sheet("sh-t1", "tripT", "R311", 2, t("08:40"), 1),
                           marshal("mr-t1", "tripT", "R311", 2, t("08:41"), 1),
                           sheet("sh-l1", "tripL", "R312", 3, t("08:40"), 1),
                           marshal("mr-l1", "tripL", "R312", 3, t("08:41"), 1),
                           sheet("sh-l2", "tripL", "R312", 4, t("08:52"), 2),
                           marshal("mr-l2", "tripL", "R312", 4, t("08:53"), 2)]
        return tb

    def test_same_minute_different_trips_get_different_gates(self):
        tb = self.world()
        ctx = starter.prepare(tb)
        for _ in range(2):  # order of asking must not matter
            leela = ask(tb, self.L_LOGIN, t("08:53"), ctx=ctx)
            tej = ask(tb, self.T_LOGIN, t("08:53"), ctx=ctx)
            self.assertEqual(tej["decision"], {"route": "R311", "gate": 2, "sheet": "sh-t1", "marshal": "mr-t1"})
            self.assertEqual(leela["decision"], {"route": "R312", "gate": 4, "sheet": "sh-l2", "marshal": "mr-l2"})
            self.assertEqual(tej["passage"]["trip"], "tripT")
            self.assertEqual(leela["passage"]["trip"], "tripL")

    def test_the_minute_between_new_sheet_and_new_confirmation(self):
        tb = self.world()
        ctx = starter.prepare(tb)
        before = ask(tb, self.L_LOGIN, t("08:51"), ctx=ctx)
        self.assertSub(before["decision"], gate=3, sheet="sh-l1", marshal="mr-l1")
        mid = ask(tb, self.L_LOGIN, t("08:52"), ctx=ctx)
        self.assertSub(mid["decision"], route="R312", gate=None, sheet="sh-l2")
        tej_mid = ask(tb, self.T_LOGIN, t("08:52"), ctx=ctx)
        self.assertSub(tej_mid["decision"], gate=2, sheet="sh-t1", marshal="mr-t1")


if __name__ == "__main__":
    unittest.main()
