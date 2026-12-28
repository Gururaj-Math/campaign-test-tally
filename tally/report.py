"""What a month looked like."""

from collections import defaultdict

from .dates import month_key, week_key
from .models import Transaction
from .money import format_cents, percent


def monthly_report(transactions: list[Transaction], month: str) -> dict:
    """Totals, spending by category, the top payees and the weeks of one month.

    Income is what came in (positive), expense is what went out, as a positive number.
    Categories are ordered by expense, largest first, then by name. Payees are grouped
    whatever their case, shown as first written, and the top three are kept.
    """
    items = [item for item in transactions if month_key(item.date) == month]
    income = sum(item.amount_cents for item in items if item.amount_cents > 0)
    expense = -sum(item.amount_cents for item in items if item.amount_cents < 0)

    spent: dict[str, int] = defaultdict(int)
    count: dict[str, int] = defaultdict(int)
    payees: dict[str, list] = {}
    weeks: dict[str, int] = defaultdict(int)
    for item in sorted(items, key=lambda item: (item.date, item.id)):
        weeks[week_key(item.date)] += item.amount_cents
        if item.amount_cents >= 0:
            continue
        spent[item.category] += -item.amount_cents
        count[item.category] += 1
        entry = payees.setdefault(item.payee.casefold(), [item.payee, 0])
        entry[1] += -item.amount_cents

    by_category = [
        {"category": name, "cents": cents, "count": count[name], "percent": percent(cents, expense)}
        for name, cents in sorted(spent.items(), key=lambda pair: (-pair[1], pair[0]))
    ]
    top = sorted(payees.values(), key=lambda entry: (-entry[1], entry[0].casefold()))[:3]
    return {
        "month": month,
        "transactions": len(items),
        "income_cents": income,
        "expense_cents": expense,
        "net_cents": income - expense,
        "by_category": by_category,
        "top_payees": [{"payee": name, "cents": cents} for name, cents in top],
        "weeks": [{"week": week, "net_cents": weeks[week]} for week in sorted(weeks)],
    }


def render_text(report: dict) -> str:
    """The report as a table for a terminal."""
    lines = [
        f"Report for {report['month']} ({report['transactions']} transactions)",
        f"  Income   {format_cents(report['income_cents']):>12}",
        f"  Expense  {format_cents(report['expense_cents']):>12}",
        f"  Net      {format_cents(report['net_cents']):>12}",
    ]
    if report["by_category"]:
        lines += ["", f"  {'Category':<16}{'Spent':>12}{'Share':>8}{'Count':>7}"]
        lines += [
            f"  {row['category'][:16]:<16}{format_cents(row['cents']):>12}{row['percent'] + '%':>8}{row['count']:>7}"
            for row in report["by_category"]
        ]
    if report["top_payees"]:
        lines += ["", "  Top payees"]
        lines += [
            f"  {place}. {row['payee']} ({format_cents(row['cents'])})"
            for place, row in enumerate(report["top_payees"], start=1)
        ]
    return "\n".join(lines) + "\n"
