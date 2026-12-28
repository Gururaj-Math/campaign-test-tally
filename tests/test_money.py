import unittest

from tally.money import MoneyError, format_cents, parse_amount, percent, split_evenly


class ParseAmount(unittest.TestCase):
    def test_reads_common_spellings(self):
        for text, cents in [("12.50", 1250), ("-12.5", -1250), ("+3", 300), ("$1,234.56", 123456),
                            ("(12.50)", -1250), ("(-4.20)", 420), (" 7 ", 700), (".5", 50), ("1e2", 10000)]:
            with self.subTest(text):
                self.assertEqual(parse_amount(text), cents)

    def test_rounds_half_to_even(self):
        self.assertEqual([parse_amount(t) for t in ("0.125", "0.135", "0.005", "0.015", "-0.125")],
                         [12, 14, 0, 2, -12])

    def test_keeps_amounts_larger_than_64_bits(self):
        self.assertEqual(parse_amount("1234567890123456789012.34"), 123456789012345678901234)

    def test_refuses_what_is_not_an_amount(self):
        for text in ("", "abc", "NaN", "Infinity", "()", "1.2.3", "--5", "1,2,3x"):
            with self.subTest(text), self.assertRaises(MoneyError):
                parse_amount(text)


class Format(unittest.TestCase):
    def test_groups_thousands_and_keeps_the_sign(self):
        self.assertEqual([format_cents(c) for c in (0, 5, -5, 123456, -123456789)],
                         ["0.00", "0.05", "-0.05", "1,234.56", "-1,234,567.89"])


class Split(unittest.TestCase):
    def test_parts_add_up_and_the_first_take_the_remainder(self):
        self.assertEqual(split_evenly(100, 3), [34, 33, 33])
        self.assertEqual(split_evenly(-100, 3), [-33, -33, -34])
        self.assertEqual(split_evenly(-1, 2), [0, -1])
        self.assertEqual(split_evenly(0, 4), [0, 0, 0, 0])
        for cents in (-1001, -7, 7, 1001):
            for parts in (1, 2, 3, 7):
                self.assertEqual(sum(split_evenly(cents, parts)), cents)

    def test_needs_at_least_one_part(self):
        with self.assertRaises(MoneyError):
            split_evenly(100, 0)


class Percent(unittest.TestCase):
    def test_one_decimal_half_to_even(self):
        self.assertEqual([percent(1, 8), percent(3, 8), percent(1, 3), percent(5, 5), percent(1, 0)],
                         ["12.5", "37.5", "33.3", "100.0", "0.0"])
        self.assertEqual([percent(1, 80), percent(3, 80), percent(125, 10000)], ["1.2", "3.8", "1.2"])


if __name__ == "__main__":
    unittest.main()
