"""Live-change tests on a small invented room (tests/data/base). Standard library only.

Run from the Renewal folder:  python3 -m unittest discover -s tests -v

Every expected value below was worked out by hand from GUIDE.md, not copied from the solution.
Hand arithmetic for the base room (org TW, task task-ng1, lot NG-D7):
  original = Fleet 2,00,000/month x 12                                   = 2,400,000
  riders   = doc-ra2 (series A, latest signed and in effect) + doc-rc1 (series C)
             doc-ra3 is a draft, doc-ra4 is effective only in 2027
  current  = 2,400,000 + Standby 60,000 x 12 - Service credit 10,000 x 12  = 3,000,000
  quote r1 = Fleet 2,50,000 x 12 + Dispatch 10,000 x 12                    = 3,120,000 annual
             increase 120,000, bps 10,000 x 120,000 / 3,000,000            = 400
             year one 3,120,000 + Mobilisation 50,000                      = 3,170,000
  task due 2026-12-14T09:30+00:00 = 15:00 India time, so the reminder rings at 14:45.
"""
import contextlib
import io
import json
import sys
import unittest
from fractions import Fraction
from pathlib import Path

RENEWAL = Path(__file__).resolve().parents[1]
if str(RENEWAL) not in sys.path:
    sys.path.insert(0, str(RENEWAL))

from chief.engine import GROUPS, Chief  # noqa: E402
from chief.money import round_half_away  # noqa: E402
from chief.store import TABLES, Store  # noqa: E402

BASE = Path(__file__).resolve().parent / 'data' / 'base'
if not (BASE / 'questions.jsonl').is_file():
    raise unittest.SkipTest('our synthetic test room (tests/data/base) is not included in this copy')
ORG, ROOM, TASK = 'TW', 'room-ng1', 'task-ng1'
LEAD = 'st-lead'
SUPPLIER = 'ravi.supplier@bluegate.example'
DESK = 'nagpur.days@bluegate.example'
OWNER_EMAIL = 'nila.varden@harbor.example'
NEW_EMAIL = 'wren.calloway@harbor.example'
CUTOFF = '2026-12-14T17:00+05:30'
DUE = '2026-12-14T15:00+05:30'
RING = '2026-12-14T14:45+05:30'
QUOTE_HEAD = 'Tariff letter NG-D7. Quoted separately. Prices exclude taxes. Service is for twelve months.\n'


def load_tables():
    tables = {}
    for name in TABLES:
        with (BASE / (name + '.jsonl')).open(encoding='utf-8') as handle:
            tables[name] = [json.loads(line) for line in handle if line.strip()]
    return tables


def question(at, viewer=LEAD):
    return {'id': 'q-' + at, 'org': ORG, 'viewer': viewer, 'task': TASK, 'at': at, 'text': 'Status?'}


def quote_doc(doc_id, at, revision, lines, lot='NG-D7', access_ends=None):
    return {'id': doc_id, 'org': ORG, 'room': ROOM, 'at': at, 'kind': 'quotation',
            'title': 'Bluegate Coaches / Renewal r%d' % revision, 'author': None, 'docket': 'file-ng1',
            'parent': 'doc-ag1', 'status': 'issued', 'effective': at, 'text': QUOTE_HEAD + lines,
            'revision': revision, 'lot': lot, 'access_ends': access_ends}


def mail(mail_id, at, sender, to, body, delivery, files=()):
    return {'id': mail_id, 'org': ORG, 'room': ROOM, 'at': at, 'thread': 'th-' + mail_id, 'sender': sender,
            'to': to, 'subject': 'Day shift renewal', 'body': body, 'delivery': delivery, 'files': list(files)}


def hold(mail_id, at, sender=OWNER_EMAIL, to=DESK, lot='NG-D7', delivery='delivered'):
    return mail(mail_id, at, sender, to, 'HOLD %s / Monday day shift\nPlease keep 12 buses.' % lot, delivery)


def chat(chat_id, at, writer, text, link=TASK):
    return {'id': chat_id, 'org': ORG, 'room': ROOM, 'at': at, 'writer': writer, 'text': text, 'link': link}


def signoff(so_id, at, quote, by, decision):
    return {'id': so_id, 'org': ORG, 'room': ROOM, 'at': at, 'quote': quote, 'by': by, 'decision': decision}


# Quote r2: Fleet 30,00,150/year + Dispatch 7,500 x 12 = 3,090,150; increase 90,150;
# bps = 10,000 x 90,150 / 3,000,000 = 300.5 -> 301 (half away from zero); no mobilisation.
QUOTE_R2_LINES = ('Fleet | INR 30,00,150 | year\nDispatch | INR 7,500 | month\nMobilisation | INR 0 | once\n'
                  'Optional GPS | INR 5,000 | month\nRefundable deposit | INR 1,00,000 | once')


class LiveChangeTest(unittest.TestCase):

    def setUp(self):
        self.store = Store.from_tables(load_tables())
        self.chief = Chief(self.store)

    def ask(self, at, viewer=LEAD):
        return self.chief.answer(question(at, viewer))

    def add(self, table, row):
        self.assertTrue(self.store.add(table, row), 'new record %s should be accepted' % row['id'])

    def add_quote_r2(self):
        self.add('documents', quote_doc('doc-q2', '2026-12-14T12:00+05:30', 2, QUOTE_R2_LINES))
        self.add('mail', mail('mail-q2', '2026-12-14T12:05+05:30', SUPPLIER, OWNER_EMAIL, 'Revision 2.',
                              'received', ['doc-q2']))

    # --- base snapshot ---------------------------------------------------------------------

    def test_base_answer_early(self):
        got = self.ask('2026-12-14T09:00+05:30')
        agr = dict(got['agreement'], riders=sorted(got['agreement']['riders']))
        self.assertEqual(agr, {'source': 'doc-ag1', 'riders': ['doc-ra2', 'doc-rc1'], 'lot': 'NG-D7',
                               'desk': DESK, 'cutoff': CUTOFF, 'original': 2400000, 'current': 3000000})
        # doc-q1 was mailed twice by the supplier: cite the most recent qualifying letter.
        self.assertEqual(got['price'], {'quote': 'doc-q1', 'letter': 'mail-q1b', 'annual': 3120000,
                                        'increase': 120000, 'bps': 400, 'year_one': 3170000})
        # chat-2 is a VP pause, but linked to another task, so it is not this task's instruction.
        self.assertEqual(got['approval'], {'instruction': None, 'paused': False, 'policy': 'pol-1', 'vp': None,
                                           'finance': 'so-fin1', 'over_limit': False, 'cleared': False})
        # ho-1 is only a proposal: the task owner stays responsible.
        self.assertEqual(got['followup'], {'owner': 'st-owner', 'handoff': None, 'due': DUE,
                                           'state': 'open', 'receipt': None})
        # rem-1 is recorded at 10:00, so at 09:00 there is no ledger row yet.
        self.assertEqual(got['next'], {'action': 'request_hold', 'reminder': 'create', 'ring': RING, 'ledger': None})

    def test_matching_live_reminder_is_kept(self):
        # rem-1: owner st-owner, due 09:15Z = 14:45 India time, open -> same owner and ring time.
        got = self.ask('2026-12-14T11:00+05:30')
        self.assertEqual(got['next'], {'action': 'request_hold', 'reminder': 'keep', 'ring': RING, 'ledger': 'rem-1'})

    def test_closed_reminder_is_ledger_but_not_live(self):
        self.add('reminders', {'id': 'rem-2', 'org': ORG, 'room': ROOM, 'at': '2026-12-14T11:30+05:30',
                               'task': TASK, 'owner': 'st-owner', 'due': '2026-12-14T14:45+05:30',
                               'status': 'closed'})
        got = self.ask('2026-12-14T12:00+05:30')
        self.assertEqual(got['next']['ledger'], 'rem-2')
        self.assertEqual(got['next']['reminder'], 'create')

    # --- price -------------------------------------------------------------------------------

    def test_higher_revision_from_supplier_changes_price(self):
        self.add_quote_r2()
        before = self.ask('2026-12-14T11:59+05:30')
        self.assertEqual(before['price']['quote'], 'doc-q1')
        got = self.ask('2026-12-14T12:30+05:30')
        self.assertEqual(got['price'], {'quote': 'doc-q2', 'letter': 'mail-q2', 'annual': 3090150,
                                        'increase': 90150, 'bps': 301, 'year_one': 3090150})
        # Finance cleared doc-q1, not the exact new quote.
        self.assertIsNone(got['approval']['finance'])
        self.assertFalse(got['approval']['cleared'])
        self.assertFalse(got['approval']['over_limit'])  # 300.5 <= 500 and 3,090,150 <= 3,500,000

    def test_look_alike_sender_and_wrong_lot_do_not_change_price(self):
        self.add_quote_r2()
        expected = self.ask('2026-12-14T12:30+05:30')['price']
        big = 'Fleet | INR 1,00,000 | month\nDispatch | INR 0 | month'
        self.add('documents', quote_doc('doc-q3', '2026-12-14T12:40+05:30', 3, big))
        self.add('mail', mail('mail-q3', '2026-12-14T12:41+05:30', 'ravi.supplier@bluegate-coaches.example',
                              OWNER_EMAIL, 'Revision 3.', 'received', ['doc-q3']))
        self.add('documents', quote_doc('doc-q4', '2026-12-14T12:50+05:30', 4, big, lot='NG-D7-B'))
        self.add('mail', mail('mail-q4', '2026-12-14T12:51+05:30', SUPPLIER, OWNER_EMAIL, 'Revision 4.',
                              'received', ['doc-q4']))
        self.assertEqual(self.ask('2026-12-14T13:00+05:30')['price'], expected)

    def test_quote_blocked_at_access_ends(self):
        self.add_quote_r2()
        self.add('documents', quote_doc('doc-q5', '2026-12-14T12:40+05:30', 5,
                                        'Fleet | INR 2,60,000 | month\nDispatch | INR 0 | month',
                                        access_ends='2026-12-14T13:00+05:30'))
        self.add('mail', mail('mail-q5', '2026-12-14T12:41+05:30', SUPPLIER, OWNER_EMAIL, 'Revision 5.',
                              'received', ['doc-q5']))
        self.assertEqual(self.ask('2026-12-14T12:59+05:30')['price']['quote'], 'doc-q5')
        self.assertEqual(self.ask('2026-12-14T13:00+05:30')['price']['quote'], 'doc-q2')

    def test_price_cut_rounds_negative_half_away_from_zero(self):
        # Fleet 28,19,850/year + Dispatch 7,500 x 12 = 2,909,850; increase -90,150; bps -300.5 -> -301.
        self.add('documents', quote_doc('doc-q6', '2026-12-14T12:00+05:30', 6,
                                        'Fleet | INR 28,19,850 | year\nDispatch | INR 7,500 | month'))
        self.add('mail', mail('mail-q6', '2026-12-14T12:05+05:30', SUPPLIER, OWNER_EMAIL, 'Revision 6.',
                              'received', ['doc-q6']))
        got = self.ask('2026-12-14T12:30+05:30')['price']
        self.assertEqual(got, {'quote': 'doc-q6', 'letter': 'mail-q6', 'annual': 2909850,
                               'increase': -90150, 'bps': -301, 'year_one': 2909850})

    # --- approval ----------------------------------------------------------------------------

    def test_vp_approval_clears_price_within_limits(self):
        self.add('signoffs', signoff('so-vp1', '2026-12-14T10:30+05:30', 'doc-q1', 'st-vp', 'approved'))
        got = self.ask('2026-12-14T11:00+05:30')
        self.assertEqual(got['approval']['vp'], 'so-vp1')
        self.assertTrue(got['approval']['cleared'])
        self.assertEqual(got['next']['action'], 'review_price')

    def test_over_limit_needs_vp_exception(self):
        self.add('signoffs', signoff('so-vp1', '2026-12-14T10:30+05:30', 'doc-q1', 'st-vp', 'approved'))
        self.add('policy', {'id': 'pol-2', 'org': ORG, 'room': ROOM, 'at': '2026-12-14T11:00+05:30',
                            'vp': 'st-vp', 'finance': 'st-fin', 'max_bps': 300, 'year_one_limit': 3500000,
                            'note': 'Tighter limit.'})
        got = self.ask('2026-12-14T11:10+05:30')['approval']
        self.assertEqual(got['policy'], 'pol-2')
        self.assertTrue(got['over_limit'])  # 400 > 300
        self.assertFalse(got['cleared'])    # 'approved' is not enough above a limit
        self.add('signoffs', signoff('so-vp2', '2026-12-14T11:20+05:30', 'doc-q1', 'st-vp', 'exception'))
        got = self.ask('2026-12-14T11:30+05:30')
        self.assertEqual(got['approval']['vp'], 'so-vp2')
        self.assertTrue(got['approval']['cleared'])
        self.assertEqual(got['next']['action'], 'review_price')

    def test_vp_pause_then_later_instruction_replaces_it(self):
        self.add('chat', chat('chat-p', '2026-12-14T11:00+05:30', 'st-vp',
                              'Pause supplier contact until Finance reviews the rate.'))
        got = self.ask('2026-12-14T11:30+05:30')
        self.assertEqual(got['approval']['instruction'], 'chat-p')
        self.assertTrue(got['approval']['paused'])
        self.assertEqual(got['next']['action'], 'pause_contact')
        # A pause-like message from someone else is not a VP instruction.
        self.add('chat', chat('chat-x', '2026-12-14T11:45+05:30', 'st-other', 'Pause supplier contact, please.'))
        self.assertEqual(self.ask('2026-12-14T11:50+05:30')['approval']['instruction'], 'chat-p')
        self.add('chat', chat('chat-r', '2026-12-14T12:00+05:30', 'st-vp', 'Go ahead with the capacity request.'))
        got = self.ask('2026-12-14T12:30+05:30')
        self.assertEqual(got['approval']['instruction'], 'chat-r')
        self.assertFalse(got['approval']['paused'])
        self.assertEqual(got['next']['action'], 'request_hold')

    # --- follow-up: HOLD receipts ------------------------------------------------------------

    def test_invalid_hold_mails_give_no_receipt(self):
        self.add('mail', hold('mail-h1', '2026-12-14T13:00+05:30', delivery='bounced'))
        self.add('mail', hold('mail-h2', '2026-12-14T13:05+05:30', to='nagpur.nights@bluegate.example'))
        self.add('mail', hold('mail-h3', '2026-12-14T13:10+05:30', lot='NG-D7-B'))
        self.add('mail', hold('mail-h4', '2026-12-14T13:15+05:30', sender='pell.durand@harbor.example'))
        self.add('mail', hold('mail-h5', '2026-12-14T13:20+05:30', delivery='draft'))
        got = self.ask('2026-12-14T13:30+05:30')
        self.assertIsNone(got['followup']['receipt'])
        self.assertEqual(got['followup']['state'], 'open')
        self.assertEqual(got['next']['action'], 'request_hold')

    def test_valid_hold_before_due_is_kept_and_closes(self):
        self.add('mail', hold('mail-h1', '2026-12-14T13:00+05:30', delivery='bounced'))
        self.add('mail', hold('mail-ok', '2026-12-14T14:00+05:30'))
        self.add('mail', hold('mail-ok2', '2026-12-14T14:10+05:30'))
        self.assertIsNone(self.ask('2026-12-14T13:59+05:30')['followup']['receipt'])
        got = self.ask('2026-12-14T14:30+05:30')
        self.assertEqual(got['followup'], {'owner': 'st-owner', 'handoff': None, 'due': DUE,
                                           'state': 'kept', 'receipt': 'mail-ok'})
        self.assertEqual(got['next'], {'action': 'closed', 'reminder': 'cancel', 'ring': None, 'ledger': 'rem-1'})

    def test_valid_hold_after_due_is_late(self):
        self.add('mail', hold('mail-late', '2026-12-14T15:30+05:30', sender='oren.paltry@harbor.example'))
        self.assertEqual(self.ask('2026-12-14T15:20+05:30')['followup']['state'], 'overdue')
        got = self.ask('2026-12-14T15:45+05:30')
        self.assertEqual(got['followup']['state'], 'late')
        self.assertEqual(got['followup']['receipt'], 'mail-late')
        self.assertEqual(got['next']['action'], 'closed')

    # --- access --------------------------------------------------------------------------------

    def test_revoked_access_hides_everything(self):
        self.add('access', {'id': 'acc-2', 'org': ORG, 'room': ROOM, 'at': '2026-12-14T12:00+05:30',
                            'viewer': LEAD, 'state': 'revoke'})
        self.assertIsNotNone(self.ask('2026-12-14T11:59+05:30')['agreement'])
        got = self.ask('2026-12-14T12:00+05:30')  # revocations are exclusive: gone at that instant
        self.assertEqual(got, {group: None for group in GROUPS})
        # A viewer with no grant at all sees nothing either.
        self.assertEqual(self.ask('2026-12-14T11:00+05:30', viewer='st-other'), {group: None for group in GROUPS})

    # --- handoffs -----------------------------------------------------------------------------

    def test_accepted_handoff_moves_owner_and_proposal_does_not(self):
        self.add('handoffs', {'id': 'ho-2', 'org': ORG, 'room': ROOM, 'at': '2026-12-14T12:30+05:30',
                              'task': TASK, 'to': 'st-new', 'status': 'accepted'})
        self.add('handoffs', {'id': 'ho-3', 'org': ORG, 'room': ROOM, 'at': '2026-12-14T12:45+05:30',
                              'task': TASK, 'to': 'st-other', 'status': 'proposed'})
        got = self.ask('2026-12-14T13:00+05:30')
        self.assertEqual(got['followup']['owner'], 'st-new')
        self.assertEqual(got['followup']['handoff'], 'ho-2')
        # rem-1 belongs to the previous owner, so the one reminder is replaced.
        self.assertEqual(got['next'], {'action': 'request_hold', 'reminder': 'replace', 'ring': RING,
                                       'ledger': 'rem-1'})

    def test_hold_must_come_from_the_then_owner(self):
        self.add('handoffs', {'id': 'ho-2', 'org': ORG, 'room': ROOM, 'at': '2026-12-14T12:30+05:30',
                              'task': TASK, 'to': 'st-new', 'status': 'accepted'})
        self.add('mail', hold('mail-old', '2026-12-14T13:00+05:30', sender=OWNER_EMAIL))
        self.assertIsNone(self.ask('2026-12-14T13:05+05:30')['followup']['receipt'])
        self.add('mail', hold('mail-new', '2026-12-14T13:10+05:30', sender=NEW_EMAIL))
        got = self.ask('2026-12-14T13:15+05:30')['followup']
        self.assertEqual((got['receipt'], got['owner'], got['state']), ('mail-new', 'st-new', 'kept'))

    # --- duplicates and caching ----------------------------------------------------------------

    def test_replayed_record_is_ignored_and_not_recomputed(self):
        q = question('2026-12-14T12:30+05:30')
        first = self.chief.answer(q)
        computed = self.chief.computed
        with (BASE / 'mail.jsonl').open(encoding='utf-8') as handle:
            replay = json.loads(handle.readline())
        self.assertFalse(self.store.add('mail', replay))
        self.assertEqual(self.chief.answer(q), first)
        self.assertEqual(self.chief.computed, computed)
        # A genuinely new record in the room does trigger a recompute.
        self.add('chat', chat('chat-n', '2026-12-14T12:10+05:30', 'st-owner', 'Checking in.'))
        self.chief.answer(q)
        self.assertEqual(self.chief.computed, computed + 1)

    def test_corrected_record_replaces_the_old_copy(self):
        # Same id, new content: the bounced HOLD is corrected to delivered, so it becomes the receipt.
        q = question('2026-12-14T14:30+05:30')
        self.add('mail', hold('mail-fix', '2026-12-14T14:00+05:30', delivery='bounced'))
        self.assertIsNone(self.chief.answer(q)['followup']['receipt'])
        self.add('mail', hold('mail-fix', '2026-12-14T14:00+05:30'))
        self.assertEqual(self.chief.answer(q)['followup']['receipt'], 'mail-fix')
        self.assertEqual([m['id'] for m in self.store.room(ORG, ROOM, 'mail')].count('mail-fix'), 1)

    def test_malformed_record_is_skipped_not_fatal(self):
        q = question('2026-12-14T12:30+05:30')
        first = self.chief.answer(q)
        with contextlib.redirect_stderr(io.StringIO()) as err:
            self.assertFalse(self.store.add('mail', {'id': 'no-org-or-room'}))
        self.assertIn('WARNING', err.getvalue())
        self.assertEqual(self.store.skipped, 1)
        self.assertEqual(self.chief.answer(q), first)

    # --- cut-off -------------------------------------------------------------------------------

    def test_no_receipt_by_cutoff_expires_and_escalates(self):
        self.add('mail', hold('mail-at-cutoff', CUTOFF))  # the cut-off is exclusive
        before = self.ask('2026-12-14T16:59+05:30')
        self.assertEqual(before['followup']['state'], 'overdue')
        self.assertEqual(before['next'], {'action': 'request_hold', 'reminder': 'keep', 'ring': RING,
                                          'ledger': 'rem-1'})
        got = self.ask(CUTOFF)
        self.assertEqual(got['followup']['state'], 'expired')
        self.assertIsNone(got['followup']['receipt'])
        self.assertEqual(got['next'], {'action': 'escalate', 'reminder': 'cancel', 'ring': None, 'ledger': 'rem-1'})


class RoundingTest(unittest.TestCase):

    def test_half_away_from_zero(self):
        cases = [(Fraction(1, 2), 1), (Fraction(-1, 2), -1), (Fraction(5, 2), 3), (Fraction(-5, 2), -3),
                 (Fraction(601, 2), 301), (Fraction(-601, 2), -301), (Fraction(7, 3), 2), (Fraction(-7, 3), -2),
                 (Fraction(2499, 10), 250), (Fraction(24949, 100), 249), (Fraction(0), 0), (Fraction(400), 400)]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(round_half_away(value), expected)


if __name__ == '__main__':
    unittest.main()
