"""Bank exports in, spreadsheets out."""

import csv
import io

from .dates import DateError, parse_date
from .models import Transaction
from .money import MoneyError, format_cents, parse_amount
from .rules import Rule, categorize

COLUMNS = ("id", "date", "payee", "amount", "category", "note")


class CsvError(ValueError):
    """The file has no usable header."""


def import_csv(
    text: str, existing: list[Transaction], rules: tuple[Rule, ...], first_id: int
) -> tuple[list[Transaction], int, list[str]]:
    """Read rows into new transactions.

    The header is matched whatever its case and spacing. A row that repeats a transaction
    already in the ledger, or an earlier row of this file, is skipped. A bad row is reported
    with its line number and does not stop the import. Returns (added, skipped, errors).
    """
    reader = csv.reader(io.StringIO(text.lstrip("\ufeff")))
    try:
        header = [name.strip().casefold() for name in next(reader)]
    except StopIteration:
        raise CsvError("the file is empty") from None
    missing = [name for name in ("date", "payee", "amount") if name not in header]
    if missing:
        raise CsvError("missing column: " + ", ".join(missing))
    seen = {item.key() for item in existing}
    added: list[Transaction] = []
    skipped, errors = 0, []
    for row in reader:
        if not any(cell.strip() for cell in row):
            continue
        cells = dict(zip(header, (cell.strip() for cell in row)))
        try:
            when = parse_date(cells.get("date", ""))
            amount = parse_amount(cells.get("amount", ""))
        except (DateError, MoneyError) as error:
            errors.append(f"line {reader.line_num}: {error}")
            continue
        payee = cells.get("payee", "")
        if not payee:
            errors.append(f"line {reader.line_num}: payee is empty")
            continue
        item = Transaction(
            id=first_id + len(added),
            date=when,
            payee=payee,
            amount_cents=amount,
            category=cells.get("category") or categorize(payee, rules),
            note=cells.get("note", ""),
        )
        if item.key() in seen:
            skipped += 1
            continue
        seen.add(item.key())
        added.append(item)
    return added, skipped, errors


def export_csv(transactions: list[Transaction]) -> str:
    """Rows ordered by date, then id. Lines end with a line feed only."""
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    for item in sorted(transactions, key=lambda item: (item.date, item.id)):
        writer.writerow(
            [item.id, item.date, item.payee, format_cents(item.amount_cents), item.category, item.note]
        )
    return out.getvalue()
