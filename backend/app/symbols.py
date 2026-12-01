"""Stock-only symbol rule.

Format check only: US-style tickers such as AAPL or BRK.B. It cannot tell an ETF,
fund, or ADR from a common stock without a security-type reference list.
"""

import re

_TICKER = re.compile(r"^[A-Z]{1,5}(\.[A-Z])?$")


def normalize_stock_symbol(raw: str) -> str:
    symbol = raw.strip().upper()
    if not _TICKER.match(symbol):
        raise ValueError(f"'{raw}' is not a stock ticker (expected format like AAPL or BRK.B)")
    return symbol
