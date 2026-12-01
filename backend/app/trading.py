"""Manual trades on real portfolios. The user records trades they made; no decisions involved."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Portfolio, Snapshot, Trade
from app.money import to_decimal
from app.portfolio_math import add_to_position, realized_pnl_on_sell
from app.symbols import normalize_stock_symbol
from app.valuation import value_holdings

_EPS = Decimal("0.000000001")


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
) -> Trade:
    quantity, price, fee = to_decimal(quantity), to_decimal(price), to_decimal(fee)
    p = session.get(Portfolio, portfolio_id)
    if p is None:
        raise LookupError(f"portfolio {portfolio_id} not found")
    if p.kind != "real":
        raise ValueError("manual trades are only allowed on real portfolios")

    symbol = normalize_stock_symbol(symbol)
    side = side.upper()
    if side not in ("BUY", "SELL"):
        raise ValueError("side must be BUY or SELL")
    if quantity <= 0 or price <= 0:
        raise ValueError("quantity and price must be positive")
    if fee < 0:
        raise ValueError("fee cannot be negative")

    amount = quantity * price
    held = next((h for h in p.holdings if h.symbol == symbol), None)
    realized = Decimal(0)

    if side == "BUY":
        cost = amount + fee
        if cost > p.cash + _EPS:
            raise ValueError(f"insufficient cash: need {cost:.2f}, have {p.cash:.2f}")
        p.cash -= cost
        if held is None:
            held = _new_holding(symbol, quantity, price, fee)
            p.holdings.append(held)
        else:
            held.quantity, held.avg_cost = add_to_position(
                old_qty=held.quantity, old_avg=held.avg_cost, qty=quantity, price=price, fee=fee
            )
    else:
        held_qty = held.quantity if held else Decimal(0)
        if quantity > held_qty + _EPS:
            raise ValueError(f"cannot sell {quantity} {symbol}: holds {held_qty}")
        realized = realized_pnl_on_sell(avg_cost=held.avg_cost, quantity=quantity, price=price, fee=fee)
        p.cash += amount - fee
        if quantity >= held_qty - _EPS:
            p.holdings.remove(held)
        else:
            held.quantity = held_qty - quantity

    trade = Trade(
        portfolio_id=p.id,
        date=on,
        symbol=symbol,
        side=side,
        quantity=quantity,
        price=price,
        amount=amount,
        reason="Manual trade",
        source="manual",
        fee=fee,
        realized_pnl=realized,
    )
    session.add(trade)
    p.current_date = max(p.current_date, on)

    if price_provider is not None:
        _upsert_snapshot(session, p, on, price_provider)

    session.commit()
    return trade


def _new_holding(symbol: str, quantity: Decimal, price: Decimal, fee: Decimal):
    from app.models import Holding

    return Holding(symbol=symbol, quantity=quantity, avg_cost=(quantity * price + fee) / quantity)


def _upsert_snapshot(session: Session, p: Portfolio, on: date, provider) -> None:
    values = value_holdings(session, p.holdings, p.id, on, provider)
    holdings_value = sum(v["value"] for v in values.values())
    existing = session.execute(
        select(Snapshot).where(Snapshot.portfolio_id == p.id, Snapshot.date == on)
    ).scalar_one_or_none()
    snap = existing or Snapshot(portfolio_id=p.id, date=on)
    snap.cash = p.cash
    snap.holdings_value = holdings_value
    snap.total_value = p.cash + holdings_value
    session.add(snap)
