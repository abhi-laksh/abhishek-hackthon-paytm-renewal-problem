"""Price-line reading: tolerant of harmless rewording, never silent about a line it cannot read."""
import sys
import unittest
from pathlib import Path

RENEWAL = Path(__file__).resolve().parents[1]
if str(RENEWAL) not in sys.path:
    sys.path.insert(0, str(RENEWAL))

from chief import money  # noqa: E402

USED = ('fleet', 'dispatch', 'mobilisation')


class PriceLineTest(unittest.TestCase):
    def test_harmless_rewording_reads_the_same_amount(self):
        for line in ('Fleet | INR 4,75,200 | month', 'Fleet | INR 4,75,200.00 | month',
                     'Fleet | INR 4,75,200 | per month', 'FLEET | Rs. 4,75,200 | monthly'):
            self.assertEqual(money.total(line, 'fleet'), 475200 * 12, line)
            self.assertEqual(money.problems(line, USED, required=('fleet',)), [], line)

    def test_unreadable_or_renamed_fleet_line_is_reported(self):
        for line in ('Fleet hire | INR 4,75,200 | month', 'Fleet | INR 4.75 lakh | month',
                     'Fleet | INR 4,75,200.50 | month', 'Fleet | INR 4,75,200 | fortnight'):
            self.assertNotEqual(money.problems(line, USED, required=('fleet',)), [], line)

    def test_an_odd_line_for_an_unused_item_does_not_block_the_price(self):
        text = 'Fleet | INR 4,75,200 | month\nOptional GPS | INR 2.5k | month'
        self.assertEqual(money.problems(text, USED, required=('fleet',)), [])


if __name__ == '__main__':
    unittest.main()
