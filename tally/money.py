"""Amounts as whole cents: reading, printing, splitting and percentages."""

from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation


class MoneyError(ValueError):
    """The text is not an amount."""


def parse_amount(text: str) -> int:
    """Read an amount into cents.

    Accepts "12.50", "-12.5", "+3", "$1,234.56" and the accounting form "(12.50)" for a
    negative. More than two decimals are rounded half to even: "0.125" is 12, "0.135" is 14.
    """
    raw = text.strip()
    negative = False
    if raw.startswith("(") and raw.endswith(")"):
        negative, raw = True, raw[1:-1].strip()
    raw = raw.replace(",", "").replace("$", "").strip()
    if raw.startswith("-"):
        negative, raw = not negative, raw[1:]
    elif raw.startswith("+"):
        raw = raw[1:]
    if not raw or raw.startswith(("-", "+")):
        raise MoneyError(f"not an amount: {text!r}")
    try:
        value = Decimal(raw)
    except InvalidOperation:
        raise MoneyError(f"not an amount: {text!r}") from None
    if not value.is_finite():
        raise MoneyError(f"not an amount: {text!r}")
    cents = int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_EVEN))
    return -cents if negative else cents


def format_cents(cents: int) -> str:
    """-123456 becomes "-1,234.56"."""
    sign = "-" if cents < 0 else ""
    whole, part = divmod(abs(cents), 100)
    return f"{sign}{whole:,}.{part:02d}"


def split_evenly(cents: int, parts: int) -> list[int]:
    """Split an amount into parts that add up to it exactly.

    The division rounds down, also for negatives, and the first parts take the remainder:
    100 in 3 is [34, 33, 33] and -100 in 3 is [-33, -33, -34].
    """
    if parts <= 0:
        raise MoneyError("parts must be at least 1")
    low, extra = divmod(cents, parts)
    return [low + 1 if index < extra else low for index in range(parts)]


def percent(part: int, whole: int) -> str:
    """The share of part in whole with one decimal, rounded half to even. "0.0" for an empty whole."""
    if whole == 0:
        return "0.0"
    share = (Decimal(part) * 100 / Decimal(whole)).quantize(Decimal("0.1"), rounding=ROUND_HALF_EVEN)
    return str(share)
