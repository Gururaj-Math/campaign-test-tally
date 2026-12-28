import tempfile
import unittest
from pathlib import Path

from tally.csvio import CsvError, export_csv, import_csv
from tally.models import ModelError, Transaction
from tally.report import monthly_report, render_text
from tally.rules import DEFAULT_RULES
from tally.store import StoreError, load, next_id, save


def tx(identity, date, payee, cents, category="uncategorized"):
    return Transaction(identity, date, payee, cents, category)


class Store(unittest.TestCase):
    def test_round_trip_keeps_text_and_orders_by_id(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tally.jsonl"
            self.assertEqual(load(path), [])
            save(path, [tx(2, "2026-01-02", "Café ☕", -350), tx(1, "2026-01-01", 'A&B <shop> "q"', 10**22)])
            self.assertEqual([item.id for item in load(path)], [1, 2])
            self.assertIn("Café ☕", path.read_text(encoding="utf-8"))
            self.assertIn("A&B <shop>", path.read_text(encoding="utf-8"))
            self.assertEqual(load(path)[0].amount_cents, 10**22)
            self.assertEqual(next_id(load(path)), 3)
            self.assertFalse(path.with_name("tally.jsonl.tmp").exists())

    def test_reports_the_bad_line(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tally.jsonl"
            path.write_text('{"id":1,"date":"2026-01-01","payee":"a","amount_cents":1}\n\nnope\n', encoding="utf-8")
            with self.assertRaisesRegex(StoreError, "tally.jsonl line 3: not JSON"):
                load(path)

    def test_refuses_values_of_the_wrong_kind(self):
        base = {"id": 1, "date": "2026-01-01", "payee": "a", "amount_cents": 1}
        for change in ({"id": True}, {"id": 0}, {"id": "1"}, {"amount_cents": 1.0}, {"amount_cents": False}, {"payee": " "}):
            with self.subTest(change), self.assertRaises(ModelError):
                Transaction.from_dict({**base, **change})


class Csv(unittest.TestCase):
    def test_import_skips_repeats_and_reports_bad_rows(self):
        text = '\ufeffDate,PAYEE , amount\n2026-04-01,Tesco,(45.10)\n2026-04-01,TESCO,-45.10\n\n"Apr 2, 2026","Smith, Jones",1\nbad,x,1\n'
        added, skipped, errors = import_csv(text, [], DEFAULT_RULES, 7)
        self.assertEqual([(i.id, i.date, i.payee, i.amount_cents, i.category) for i in added],
                         [(7, "2026-04-01", "Tesco", -4510, "groceries"), (8, "2026-04-02", "Smith, Jones", 100, "uncategorized")])
        self.assertEqual((skipped, errors), (1, ["line 6: not a date: 'bad'"]))

    def test_needs_its_columns(self):
        with self.assertRaisesRegex(CsvError, "missing column: date, amount"):
            import_csv("payee\nx\n", [], DEFAULT_RULES, 1)

    def test_export_quotes_what_needs_it(self):
        text = export_csv([tx(2, "2026-01-02", 'Say "hi", ok', -123456), tx(1, "2026-01-02", "Plain", 5)])
        self.assertEqual(text, 'id,date,payee,amount,category,note\n1,2026-01-02,Plain,0.05,uncategorized,\n'
                               '2,2026-01-02,"Say ""hi"", ok","-1,234.56",uncategorized,\n')


class Report(unittest.TestCase):
    LEDGER = [
        tx(1, "2026-12-01", "Pay", 300000, "income"), tx(2, "2026-12-01", "Tesco", -5000, "groceries"),
        tx(3, "2026-12-02", "tesco", -2550, "groceries"), tx(4, "2026-12-02", "Lidl", -7550, "groceries"),
        tx(5, "2026-12-03", "Netflix", -1100, "tv"), tx(6, "2026-12-03", "Spotify", -1100, "music"),
        tx(7, "2026-12-28", "Uber", -3333, "transport"), tx(8, "2027-01-01", "Tesco", -1000, "groceries"),
    ]

    def test_orders_categories_and_payees(self):
        report = monthly_report(self.LEDGER, "2026-12")
        self.assertEqual((report["income_cents"], report["expense_cents"], report["net_cents"]), (300000, 20633, 279367))
        self.assertEqual([(r["category"], r["cents"], r["count"], r["percent"]) for r in report["by_category"]],
                         [("groceries", 15100, 3, "73.2"), ("transport", 3333, 1, "16.2"), ("music", 1100, 1, "5.3"), ("tv", 1100, 1, "5.3")])
        self.assertEqual([row["payee"] for row in report["top_payees"]], ["Lidl", "Tesco", "Uber"])
        self.assertEqual(report["weeks"], [{"week": "2026-W49", "net_cents": 282700}, {"week": "2026-W53", "net_cents": -3333}])

    def test_an_empty_month(self):
        report = monthly_report(self.LEDGER, "2025-01")
        self.assertEqual((report["transactions"], report["by_category"], report["top_payees"], report["weeks"]), (0, [], [], []))
        self.assertEqual(render_text(report).count("\n"), 4)


if __name__ == "__main__":
    unittest.main()
