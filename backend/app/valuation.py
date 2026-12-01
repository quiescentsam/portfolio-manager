"""Latest-price lookup and holding valuation. Decimal throughout."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import LedgerTransaction, SymbolQuote, Trade
from app.money import to_decimal


def stored_quote_on(session: Session, symbol: str, on: date) -> Decimal | None:
    """The refreshed price stored for this symbol on this day, shared by every portfolio."""
    row = session.execute(
        select(SymbolQuote)
        .where(
            SymbolQuote.symbol == symbol,
            SymbolQuote.as_of >= datetime.combine(on, time.min),
            SymbolQuote.as_of < datetime.combine(on + timedelta(days=1), time.min),
        )
        .order_by(SymbolQuote.as_of.desc(), SymbolQuote.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return row.close if row else None


def latest_price(session: Session, portfolio_id: int, symbol: str, on: date, provider) -> Decimal | None:
    """Stored refresh for the day if there is one, else the price file, else the last trade price."""
    stored = stored_quote_on(session, symbol, on)
    if stored is not None:
        return stored
    if provider is not None:
        price = provider.get_close(symbol, on)
        if price is not None:
            return to_decimal(price)
    ledger_last = session.execute(
        select(LedgerTransaction)
        .where(
            LedgerTransaction.portfolio_id == portfolio_id,
            LedgerTransaction.symbol == symbol,
            LedgerTransaction.type.in_(["buy", "sell"]),
            LedgerTransaction.deleted.is_(False),
        )
        .order_by(LedgerTransaction.date.desc(), LedgerTransaction.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    if ledger_last is not None:
        return ledger_last.price
    last = session.execute(
        select(Trade)
        .where(Trade.portfolio_id == portfolio_id, Trade.symbol == symbol)
        .order_by(Trade.date.desc(), Trade.id.desc())
        .limit(1)
    ).scalar_one_or_none()
    return last.price if last else None


def value_holdings(session: Session, holdings: list, portfolio_id: int, on: date, provider) -> dict[str, dict]:
    """Per-symbol value and unrealized P&L. Falls back to avg cost if no price is known."""
    out = {}
    for h in holdings:
        price = latest_price(session, portfolio_id, h.symbol, on, provider)
        used = price if price is not None else h.avg_cost
        out[h.symbol] = {
            "price": used,
            "value": h.quantity * used,
            "unrealized_pnl": (used - h.avg_cost) * h.quantity,
        }
    return out
