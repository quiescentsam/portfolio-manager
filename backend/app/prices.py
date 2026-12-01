"""Price lookup for simulated fills.

CsvPriceProvider reads PRICE_DATA_DIR/<SYMBOL>.csv with columns `date,close`.
Replace it with a real market data provider when one is chosen.
"""

from __future__ import annotations

import bisect
import csv
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Protocol

from app.money import to_decimal


class PriceProvider(Protocol):
    def get_close(self, symbol: str, on: date) -> Decimal | None: ...


class CsvPriceProvider:
    def __init__(self, directory: str | Path):
        self._dir = Path(directory)
        self._cache: dict[str, tuple[list[date], list[Decimal]]] = {}

    def _load(self, symbol: str) -> tuple[list[date], list[Decimal]] | None:
        if symbol in self._cache:
            return self._cache[symbol]
        path = self._dir / f"{symbol}.csv"
        if not path.exists():
            return None
        rows = []
        with path.open(newline="") as f:
            for row in csv.DictReader(f):
                rows.append((date.fromisoformat(row["date"]), to_decimal(row["close"])))
        rows.sort()
        series = ([d for d, _ in rows], [c for _, c in rows])
        self._cache[symbol] = series
        return series

    def bars(self, symbol: str) -> list[dict]:
        """Open, high, low and close per day, when the file has those columns. Otherwise []."""
        path = self._dir / f"{symbol.upper()}.csv"
        if not path.exists():
            return []
        with path.open(newline="") as f:
            reader = csv.DictReader(f)
            fields = set(reader.fieldnames or [])
            if not {"open", "high", "low", "close"} <= fields:
                return []
            rows = [
                {
                    "date": date.fromisoformat(r["date"]),
                    "open": to_decimal(r["open"]),
                    "high": to_decimal(r["high"]),
                    "low": to_decimal(r["low"]),
                    "close": to_decimal(r["close"]),
                }
                for r in reader
            ]
        return sorted(rows, key=lambda b: b["date"])

    def history(self, symbol: str) -> list[tuple[date, Decimal]]:
        series = self._load(symbol.upper())
        if series is None:
            return []
        dates, closes = series
        return list(zip(dates, closes, strict=True))

    def get_close(self, symbol: str, on: date) -> Decimal | None:
        series = self._load(symbol.upper())
        if series is None:
            return None
        dates, closes = series
        i = bisect.bisect_right(dates, on)
        if i == 0:
            return None
        return closes[i - 1]
