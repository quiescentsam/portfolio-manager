"""FX rates by day. A rate is only used for the day it was entered, or the latest day before it.
Nothing is estimated: if no rate exists on or before the day, the caller is told it is missing.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FxRate

PAIRS = ("USDCAD",)


def save_rate(session: Session, pair: str, on: date, rate: Decimal, source: str) -> FxRate:
    row = session.execute(select(FxRate).where(FxRate.pair == pair, FxRate.date == on)).scalar_one_or_none()
    if row is None:
        row = FxRate(pair=pair, date=on, rate=rate, source=source)
        session.add(row)
    else:
        row.rate = rate
        row.source = source
    session.commit()
    return row


def rate_on_or_before(session: Session, pair: str, on: date) -> FxRate | None:
    return session.execute(
        select(FxRate).where(FxRate.pair == pair, FxRate.date <= on).order_by(FxRate.date.desc()).limit(1)
    ).scalar_one_or_none()
