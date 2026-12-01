"""Watchlist: the stocks being followed, and how they have performed since they were added.

A stock is added when a portfolio buys it, dated to the buy. Removing a holding does not remove the stock.
Performance uses every price we have: the price file and the stored quotes from price refresh.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import LedgerTransaction, SymbolQuote, Trade, WatchlistItem
from app.money import to_decimal
from app.symbols import normalize_stock_symbol


def watch_symbol(session: Session, symbol: str, on: date) -> None:
    """Add the stock if it is not already watched. Keeps the earliest date it was added."""
    try:
        sym = normalize_stock_symbol(symbol)
    except ValueError:
        return  # not a stock ticker, so there is nothing to watch
    item = session.execute(select(WatchlistItem).where(WatchlistItem.symbol == sym)).scalar_one_or_none()
    if item is None:
        session.add(WatchlistItem(symbol=sym, added_on=on))
    elif item.added_on is None or on < item.added_on:
        item.added_on = on


def price_series(session: Session, symbol: str, provider) -> list[tuple[date, Decimal]]:
    """One close per day, oldest first. A stored quote for a day replaces the price file's close for it."""
    points: dict[date, Decimal] = {}
    if provider is not None and hasattr(provider, "history"):
        for day, close in provider.history(symbol):
            points[day] = to_decimal(close)
    quotes = session.execute(
        select(SymbolQuote).where(SymbolQuote.symbol == symbol).order_by(SymbolQuote.as_of, SymbolQuote.id)
    ).scalars()
    for quote in quotes:
        points[quote.as_of.date()] = quote.close
    return sorted(points.items())


def _change_pct(now: Decimal, then: Decimal | None) -> Decimal | None:
    if then is None or then == 0:
        return None
    return (now - then) / then * 100


def performance(series: list[tuple[date, Decimal]], added_on: date | None) -> dict:
    """Latest price, change on the last day, and change since the day it was added."""
    if not series:
        return {"price": None, "price_date": None, "day_change_pct": None, "since_added_pct": None}
    last_day, last = series[-1]
    previous = series[-2][1] if len(series) > 1 else None
    base = None
    if added_on is not None:
        # The price on the day it was added, or the last one before that. None if we have no earlier price.
        base = next((close for day, close in reversed(series) if day <= added_on), None)
    return {
        "price": last,
        "price_date": last_day.isoformat(),
        "day_change_pct": _change_pct(last, previous),
        "since_added_pct": _change_pct(last, base),
    }


def backfill_from_trades(session: Session) -> int:
    """Watch every stock that has ever been bought, dated to its first buy. Returns how many stocks were added."""
    first_buys: dict[str, date] = {}
    for symbol, day in session.execute(
        select(LedgerTransaction.symbol, func.min(LedgerTransaction.date))
        .where(LedgerTransaction.type == "buy", LedgerTransaction.deleted.is_(False))
        .group_by(LedgerTransaction.symbol)
    ):
        if symbol:
            first_buys[symbol] = day
    for symbol, day in session.execute(
        select(Trade.symbol, func.min(Trade.date)).where(Trade.side == "BUY").group_by(Trade.symbol)
    ):
        if symbol and (symbol not in first_buys or day < first_buys[symbol]):
            first_buys[symbol] = day
    for symbol, day in first_buys.items():
        watch_symbol(session, symbol, day)
    session.commit()
    return len(first_buys)
