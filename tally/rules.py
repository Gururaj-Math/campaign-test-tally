"""Rules give a payee its category."""

import json
import re
from dataclasses import dataclass

from .models import UNCATEGORIZED


class RuleError(ValueError):
    """A rule file is not valid."""


@dataclass(frozen=True)
class Rule:
    pattern: str
    category: str
    priority: int = 0


# Patterns are searched in the payee after casefold(), so "STRASSE" matches "straße".
DEFAULT_RULES = (
    Rule(r"\b(salary|payroll)\b", "income", 100),
    Rule(r"refund", "refunds", 90),
    # Amazon is shopping, except its refunds and its video service.
    Rule(r"^(?!.*\bprime video\b).*amazon", "shopping", 50),
    Rule(r"prime video|netflix|spotify", "subscriptions", 50),
    Rule(r"(?P<shop>aldi|lidl|tesco|whole foods)", "groceries", 40),
    Rule(r"caf[eé]|coffee|espresso", "coffee", 30),
    Rule(r"\buber\b(?! eats)", "transport", 20),
    Rule(r"uber eats|deliveroo", "takeaway", 20),
    Rule(r"strasse", "rent", 10),
)


def load_rules(text: str) -> tuple[Rule, ...]:
    """Read rules from JSON: a list of {"pattern", "category", "priority"}."""
    try:
        items = json.loads(text)
    except json.JSONDecodeError as error:
        raise RuleError(f"rules are not JSON: {error.msg} at line {error.lineno}") from None
    if not isinstance(items, list):
        raise RuleError("rules must be a list")
    rules = []
    for number, item in enumerate(items, start=1):
        if not isinstance(item, dict) or "pattern" not in item or "category" not in item:
            raise RuleError(f"rule {number} needs a pattern and a category")
        try:
            re.compile(item["pattern"])
        except re.error as error:
            raise RuleError(f"rule {number} has a bad pattern: {error}") from None
        rules.append(Rule(item["pattern"], item["category"], int(item.get("priority", 0))))
    return tuple(rules)


def categorize(payee: str, rules: tuple[Rule, ...] = DEFAULT_RULES) -> str:
    """The category of the matching rule with the highest priority. Ties go to the earlier rule."""
    folded = payee.casefold()
    best: Rule | None = None
    for rule in rules:
        if re.search(rule.pattern, folded) and (best is None or rule.priority > best.priority):
            best = rule
    return best.category if best else UNCATEGORIZED
