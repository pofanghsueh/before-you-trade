"""Your own rule. Change it, then run: python3 scripts/check.py test examples/my_rule.py"""
from rules import BUY, rule


@rule("Buy after five red days", "Five falling days in a row", BUY, 7)
def five_red(t):
    return all(t.change(1, n) < 0 for n in range(5))
