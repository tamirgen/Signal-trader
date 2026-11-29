"""Hard limits enforced at the moment an order is sent.

These are deliberately constants in code, not settings in rules.yaml: a mistaken or malicious edit to the rules
(or a bad AI extraction) cannot loosen them without a reviewed code change. They are a last line of defence behind
the sizing rules in trade.py, which are stricter in normal operation ($500 per ticker, $1,000 with 2+ sources).
"""
from __future__ import annotations

import re

MAX_ORDER_USD = 1000.0       # no single order above this (the largest legitimate order is a $1,000 double-down)
MAX_RUN_USD = 4000.0         # total new buys allowed in one run
MAX_GROSS_USD = 12000.0      # total dollars in open positions allowed after this run's buys
NEVER_TRADE = frozenset({"SPY", "VOO", "IVV", "SPLG"})     # the benchmark funds; see rules.yaml benchmark.never_trade
SYMBOL_RE = re.compile(r"^[A-Z]{1,5}(\.[A-Z]{1,2})?$")


def check_buy(symbol: str, notional: float, run_total: float, gross_open: float) -> str | None:
    """None if the buy may be sent, otherwise the reason it must not be."""
    if not isinstance(symbol, str) or not SYMBOL_RE.match(symbol):
        return f"invalid symbol {symbol!r}"
    if symbol in NEVER_TRADE:
        return f"{symbol} is a benchmark fund and is never traded"
    if not (1.0 <= notional <= MAX_ORDER_USD):
        return f"order of ${notional:,.2f} is outside $1 to ${MAX_ORDER_USD:,.0f}"
    if run_total + notional > MAX_RUN_USD:
        return f"this run would buy ${run_total + notional:,.0f}, above the ${MAX_RUN_USD:,.0f} per-run limit"
    if gross_open + run_total + notional > MAX_GROSS_USD:
        return f"open positions would reach ${gross_open + run_total + notional:,.0f}, above the ${MAX_GROSS_USD:,.0f} limit"
    return None
