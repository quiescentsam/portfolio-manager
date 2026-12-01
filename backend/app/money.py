"""Exact money, quantities and rates.

Rule: money is never stored or computed as binary float. Values are Decimal in Python and
TEXT in SQLite, so every digit that went in comes back out.
"""

from __future__ import annotations

import math
from decimal import Decimal, InvalidOperation

from sqlalchemy.types import String, TypeDecorator


def to_decimal(value: object) -> Decimal:
    """Convert an input to Decimal without binary rounding.

    A float is converted through its shortest repr (0.1 -> Decimal("0.1")), which is the
    value a person typed. Non-finite numbers are refused.
    """
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, bool):
        raise TypeError("booleans are not money")
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("money must be a finite number")
        result = Decimal(repr(value))
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        try:
            result = Decimal(value.strip())
        except InvalidOperation:
            raise ValueError(f"not a number: {value!r}") from None
    else:
        raise TypeError(f"cannot convert {type(value).__name__} to Decimal")
    if not result.is_finite():
        raise ValueError("money must be a finite number")
    return result


class DecimalText(TypeDecorator):
    """Decimal stored as exact TEXT. SQLite's REAL would round it."""

    impl = String
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return str(to_decimal(value))

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        return Decimal(value)


def json_safe(value):
    """Convert Decimal values to JSON numbers for API responses (recursively).

    Calculations and storage stay exact; this is the only place money becomes a float, and it is
    the presentation boundary that the browser reads.
    """
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {k: json_safe(v) for k, v in value.items()}
    if isinstance(value, list):
        return [json_safe(v) for v in value]
    return value
