import unittest

from tally.dates import DateError, check_month, parse_date, week_key
from tally.rules import DEFAULT_RULES, Rule, RuleError, categorize, load_rules


class Dates(unittest.TestCase):
    def test_reads_every_spelling(self):
        for text in ("2026-01-31", "31/01/2026", "Jan 31, 2026", "31 Jan 2026", "20260131", "  31   jan   2026 "):
            with self.subTest(text):
                self.assertEqual(parse_date(text), "2026-01-31")
        self.assertEqual(parse_date("2026-1-5"), "2026-01-05")

    def test_refuses_days_that_do_not_exist(self):
        for text in ("2026-02-30", "29/02/2026", "01/13/2026", "", "yesterday", "2026-01-31T10:00:00"):
            with self.subTest(text), self.assertRaises(DateError):
                parse_date(text)

    def test_iso_weeks_cross_the_year(self):
        self.assertEqual([week_key(d) for d in ("2026-12-27", "2026-12-28", "2027-01-03", "2027-01-04", "2024-12-30")],
                         ["2026-W52", "2026-W53", "2026-W53", "2027-W01", "2025-W01"])

    def test_month(self):
        self.assertEqual(check_month("2026-01"), "2026-01")
        for text in ("2026-13", "January", "2026"):
            with self.assertRaises(DateError):
                check_month(text)


class Rules(unittest.TestCase):
    def test_built_in_rules(self):
        for payee, category in [
            ("AMAZON Marketplace", "shopping"), ("Amazon Prime Video", "subscriptions"), ("Amazon refund", "refunds"),
            ("Uber", "transport"), ("Uber Eats", "takeaway"), ("UBEREATS", "uncategorized"),
            ("Hauptstraße 5", "rent"), ("CAFÉ Nero", "coffee"), ("Payrolls Ltd", "uncategorized"),
            ("ACME Payroll", "income"), ("Nobody", "uncategorized"),
        ]:
            with self.subTest(payee):
                self.assertEqual(categorize(payee, DEFAULT_RULES), category)

    def test_highest_priority_wins_and_ties_go_to_the_first(self):
        rules = (Rule("shop", "first", 5), Rule("corner", "second", 5), Rule("deli", "food", 9))
        self.assertEqual(categorize("Corner Shop", rules), "first")
        self.assertEqual(categorize("Corner Shop Deli", rules), "food")

    def test_rule_files(self):
        self.assertEqual(load_rules('[{"pattern": "a", "category": "x", "priority": "3"}]'), (Rule("a", "x", 3),))
        for text in ("{}", "[1]", '[{"pattern": "(", "category": "x"}]', "not json"):
            with self.subTest(text), self.assertRaises(RuleError):
                load_rules(text)


if __name__ == "__main__":
    unittest.main()
