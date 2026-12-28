"""The command line.

Exit codes: 0 done, 1 done with rows that could not be imported, 2 wrong usage,
3 the ledger or an input cannot be read.
"""

import argparse
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

from . import __version__
from .csvio import CsvError, export_csv, import_csv
from .dates import DateError, check_month, month_key, parse_date
from .models import Transaction
from .money import MoneyError, format_cents, parse_amount
from .report import monthly_report, render_text
from .rules import DEFAULT_RULES, RuleError, categorize, load_rules
from .store import StoreError, load, next_id, save


def to_json(value) -> str:
    return json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def parser() -> argparse.ArgumentParser:
    top = argparse.ArgumentParser(prog="tally", description="A small personal ledger.")
    top.add_argument("--version", action="version", version=f"tally {__version__}")
    top.add_argument("--file", help="the ledger file (default: $TALLY_FILE, else ./tally.jsonl)")
    top.add_argument("--rules", help="a JSON file of rules to use in place of the built-in ones")
    commands = top.add_subparsers(dest="command", required=True)

    add = commands.add_parser("add", help="add one transaction")
    add.add_argument("date")
    add.add_argument("payee")
    add.add_argument("amount")
    add.add_argument("--category")
    add.add_argument("--note", default="")

    load_csv = commands.add_parser("import", help="add the rows of a CSV file ('-' reads standard input)")
    load_csv.add_argument("csv")

    show = commands.add_parser("list", help="list transactions")
    show.add_argument("--month")
    show.add_argument("--category")
    show.add_argument("--json", action="store_true")

    report = commands.add_parser("report", help="summarize one month")
    report.add_argument("month")
    report.add_argument("--json", action="store_true")

    commands.add_parser("export", help="print the ledger as CSV")
    commands.add_parser("categorize", help="give every uncategorized transaction its category again")

    serve = commands.add_parser("serve", help="serve the ledger over HTTP")
    serve.add_argument("--port", type=int, default=8765)
    return top


def run(args: argparse.Namespace) -> int:
    path = Path(args.file or os.environ.get("TALLY_FILE") or "tally.jsonl")
    rules = load_rules(Path(args.rules).read_text(encoding="utf-8")) if args.rules else DEFAULT_RULES
    ledger = load(path)

    if args.command == "add":
        item = Transaction(
            id=next_id(ledger),
            date=parse_date(args.date),
            payee=args.payee.strip(),
            amount_cents=parse_amount(args.amount),
            category=args.category or categorize(args.payee, rules),
            note=args.note,
        )
        if not item.payee:
            raise MoneyError("payee must not be empty")
        save(path, [*ledger, item])
        print(f"Added #{item.id}: {item.date} {item.payee} {format_cents(item.amount_cents)} [{item.category}]")
        return 0

    if args.command == "import":
        text = sys.stdin.read() if args.csv == "-" else Path(args.csv).read_text(encoding="utf-8")
        added, skipped, errors = import_csv(text, ledger, rules, next_id(ledger))
        if added:
            save(path, [*ledger, *added])
        print(f"Imported {len(added)}, skipped {skipped} already there, {len(errors)} with errors.")
        for error in errors:
            print(f"tally: {error}", file=sys.stderr)
        return 1 if errors else 0

    if args.command == "list":
        month = check_month(args.month) if args.month else None
        chosen = [
            item
            for item in sorted(ledger, key=lambda item: (item.date, item.id))
            if (month is None or month_key(item.date) == month)
            and (args.category is None or item.category == args.category)
        ]
        if args.json:
            sys.stdout.write(to_json([item.to_dict() for item in chosen]))
            return 0
        for item in chosen:
            print(f"{item.id:>4}  {item.date}  {format_cents(item.amount_cents):>12}  {item.category:<14}  {item.payee}")
        print(f"{len(chosen)} transaction(s), total {format_cents(sum(item.amount_cents for item in chosen))}")
        return 0

    if args.command == "report":
        report = monthly_report(ledger, check_month(args.month))
        sys.stdout.write(to_json(report) if args.json else render_text(report))
        return 0

    if args.command == "export":
        sys.stdout.write(export_csv(ledger))
        return 0

    if args.command == "categorize":
        changed = [
            replace(item, category=categorize(item.payee, rules)) if item.category == "uncategorized" else item
            for item in ledger
        ]
        moved = sum(1 for old, new in zip(ledger, changed) if old != new)
        if moved:
            save(path, changed)
        print(f"Categorized {moved} of {len(ledger)} transaction(s).")
        return 0

    from .server import serve

    serve(path, rules, args.port)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        return run(args)
    except (StoreError, CsvError, RuleError, OSError) as error:
        print(f"tally: error: {error}", file=sys.stderr)
        return 3
    except (DateError, MoneyError) as error:
        print(f"tally: error: {error}", file=sys.stderr)
        return 2
