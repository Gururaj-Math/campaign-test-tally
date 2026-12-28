"""Dates come in several spellings and are kept as ISO text (YYYY-MM-DD)."""

from datetime import date, datetime

FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%b %d, %Y", "%d %b %Y", "%Y%m%d")


class DateError(ValueError):
    """The text is not a date."""


def parse_date(text: str) -> str:
    """Read "2026-01-31", "31/01/2026", "Jan 31, 2026", "31 Jan 2026" or "20260131"."""
    raw = " ".join(text.split())
    for layout in FORMATS:
        try:
            return datetime.strptime(raw, layout).date().isoformat()
        except ValueError:
            continue
    raise DateError(f"not a date: {text!r}")


def month_key(iso: str) -> str:
    """"2026-01-31" belongs to "2026-01"."""
    return iso[:7]


def check_month(text: str) -> str:
    try:
        datetime.strptime(text, "%Y-%m")
    except ValueError:
        raise DateError(f"not a month: {text!r} (use YYYY-MM)") from None
    return text


def week_key(iso: str) -> str:
    """The ISO week: 2026-12-28 is in "2026-W53" and 2027-01-01 is too."""
    year, week, _ = date.fromisoformat(iso).isocalendar()
    return f"{year}-W{week:02d}"
