"""The ledger file: one JSON object a line, ordered by id."""

import json
import os
from pathlib import Path

from .models import ModelError, Transaction


class StoreError(Exception):
    """The ledger file cannot be read."""


def load(path: Path) -> list[Transaction]:
    """Read every transaction. A missing file is an empty ledger. Blank lines are skipped."""
    if not path.exists():
        return []
    found: list[Transaction] = []
    seen: set[int] = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if not line.strip():
            continue
        try:
            item = Transaction.from_dict(json.loads(line))
        except json.JSONDecodeError:
            raise StoreError(f"{path.name} line {number}: not JSON") from None
        except (ModelError, ValueError) as error:
            raise StoreError(f"{path.name} line {number}: {error}") from None
        if item.id in seen:
            raise StoreError(f"{path.name} line {number}: id {item.id} is used twice")
        seen.add(item.id)
        found.append(item)
    return sorted(found, key=lambda item: item.id)


def save(path: Path, transactions: list[Transaction]) -> None:
    """Write the whole ledger through a temporary file, so a crash leaves the old one."""
    lines = [
        json.dumps(item.to_dict(), ensure_ascii=False, sort_keys=True)
        for item in sorted(transactions, key=lambda item: item.id)
    ]
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    os.replace(temporary, path)


def next_id(transactions: list[Transaction]) -> int:
    return max((item.id for item in transactions), default=0) + 1
