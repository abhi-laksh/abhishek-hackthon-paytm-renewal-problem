"""Regression tests for the demo's wording helpers. They need no test data, so they run anywhere."""
import sys
import unittest
from pathlib import Path

RENEWAL = Path(__file__).resolve().parents[1]
if str(RENEWAL) not in sys.path:
    sys.path.insert(0, str(RENEWAL))

from chief import explain  # noqa: E402
from chief.store import Store  # noqa: E402

LETTER = {'id': 'mail-1', 'org': 'TW', 'room': 'room-1', 'at': '2026-12-14T12:55+05:30', 'delivery': 'received',
          'body': 'The fleet increase is 8.0%. Please read the attached fee schedule. Arjun said he would confirm by 3:30.'}


class SupplierClaimTest(unittest.TestCase):
    def test_reads_the_percentage_not_a_decision_word(self):
        # A letter that also says "confirm" once made the demo print "claims confirm%".
        store = Store.from_tables({'mail': [LETTER]})
        self.assertEqual(explain.supplier_claim(store, 'TW', 'room-1', 'mail-1'), '8.0')

    def test_no_percentage_gives_none(self):
        store = Store.from_tables({'mail': [dict(LETTER, body='Done. Please confirm the booking.')]})
        self.assertIsNone(explain.supplier_claim(store, 'TW', 'room-1', 'mail-1'))


if __name__ == '__main__':
    unittest.main()
