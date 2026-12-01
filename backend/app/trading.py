"""Manual trades on real portfolios. The user records trades they made. They are written to the
ledger; holdings and cash are derived from it, and the day's value snapshot is taken from them.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ledger_service import add_transaction, default_account, derive
from app.models import LedgerTransaction, Portfolio, Snapshot
from app.money import to_decimal
from app.portfolio_view import cash_cad, derived_holdings
from app.symbols import normalize_stock_symbol
from app.valuation import value_holdings


def record_manual_trade(
    session: Session,
    portfolio_id: int,
    *,
    side: str,
    symbol: str,
    quantity,
    price,
    fee,
    on: date,
    price_provider=None,
    currency: str = "CAD",
) -> LedgerTransaction:
    p = session.get(Portfolio, portfolio_id)
    if p is None:
        raise LookupError(f"portfolio {portfolio_id} not found")
    if p.kind != "real":
        raise ValueError("manual trades are only allowed on real portfolios")

    symbol = normalize_stock_symbol(symbol)
    side = side.upper()
    if side not in ("BUY", "SELL"):
        raise ValueError("side must be BUY or SELL")
    quantity, price, fee = to_decimal(quantity), to_decimal(price), to_decimal(fee)
    if quantity <= 0 or price <= 0:
        raise ValueError("quantity and price must be positive")
    if fee < 0:
        raise ValueError("fee cannot be negative")

    acct = default_account(session, p)
    row = add_transaction(
        session,
        portfolio_id,
        {
            "type": side.lower(),
            "date": on,
            "account_id": acct.id,
            "currency": currency,
            "symbol": symbol,
            "quantity": quantity,
            "price": price,
            "fee": fee,
        },
    )
    if price_provider is not None:
        _upsert_snapshot(session, p, on, price_provider)
        session.commit()
    return row


def _upsert_snapshot(session: Session, p: Portfolio, on: date, provider) -> None:
    state = derive(session, p.id)
    holdings = derived_holdings(state)
    values = value_holdings(session, holdings, p.id, on, provider)
    holdings_value = sum((v["value"] for v in values.values()), Decimal(0))
    cash = cash_cad(state)
    existing = session.execute(
        select(Snapshot).where(Snapshot.portfolio_id == p.id, Snapshot.date == on)
    ).scalar_one_or_none()
    snap = existing or Snapshot(portfolio_id=p.id, date=on)
    snap.cash = cash
    snap.holdings_value = holdings_value
    snap.total_value = cash + holdings_value
    session.add(snap)
