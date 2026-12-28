"""What a ledger holds."""

from dataclasses import asdict, dataclass

from .dates import parse_date

UNCATEGORIZED = "uncategorized"


class ModelError(ValueError):
    """A saved transaction is not valid."""


@dataclass(frozen=True)
class Transaction:
    id: int
    date: str
    payee: str
    amount_cents: int
    category: str = UNCATEGORIZED
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)

    @staticmethod
    def from_dict(data: dict) -> "Transaction":
        try:
            identity, amount = data["id"], data["amount_cents"]
            payee = data["payee"]
            when = parse_date(str(data["date"]))
        except KeyError as missing:
            raise ModelError(f"missing field {missing.args[0]}") from None
        # bool is an int in Python, and a saved "true" must not become 1.
        if isinstance(identity, bool) or not isinstance(identity, int) or identity < 1:
            raise ModelError("id must be a whole number from 1")
        if isinstance(amount, bool) or not isinstance(amount, int):
            raise ModelError("amount_cents must be a whole number")
        if not isinstance(payee, str) or not payee.strip():
            raise ModelError("payee must not be empty")
        return Transaction(
            id=identity,
            date=when,
            payee=payee.strip(),
            amount_cents=amount,
            category=str(data.get("category") or UNCATEGORIZED),
            note=str(data.get("note") or ""),
        )

    def key(self) -> tuple[str, str, int]:
        """Two transactions with the same key are the same purchase, whatever the payee's case."""
        return (self.date, self.payee.casefold(), self.amount_cents)
