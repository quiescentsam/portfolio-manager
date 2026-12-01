"""Advance a simulation portfolio by one day.

Each tick: ask the decision service for each stock, execute the decisions via the
executor, record decisions/trades, and save a snapshot. If the decision service
fails, the portfolio is left unchanged and the error is stored on it.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from decimal import Decimal

from sqlalchemy.orm import Session

from app.decision_client import DecisionClient
from app.execution import Executor, SimulatedExecutor
from app.models import Decision, Holding, Portfolio, Snapshot, Trade
from app.money import to_decimal
from app.portfolio_math import realized_pnl_on_sell
from app.prices import PriceProvider
from app.watchlist import watch_symbol

log = logging.getLogger(__name__)


async def tick(
    session: Session,
    portfolio_id: int,
    decision_client: DecisionClient,
    price_provider: PriceProvider,
    executor: Executor | None = None,
) -> Portfolio:
    executor = executor or SimulatedExecutor()

    p = session.get(Portfolio, portfolio_id)
    if p is None:
        raise LookupError(f"portfolio {portfolio_id} not found")
    if p.kind != "simulation" or p.status != "active":
        return p

    as_of: date = p.current_date + timedelta(days=1)

    try:
        decisions = await decision_client.get_decisions(as_of, p.universe_list)
    except Exception as exc:  # network, timeout, bad response
        p.last_error = f"Decision service failed on {as_of.isoformat()}: {exc}"
        session.commit()
        return p

    # Prices for every symbol we trade or hold today. None means no price on file.
    symbols = set(p.universe_list) | {h.symbol for h in p.holdings}
    prices: dict[str, Decimal | None] = {
        s: (None if (quote := price_provider.get_close(s, as_of)) is None else to_decimal(quote)) for s in symbols
    }

    def value_of(holding: Holding) -> Decimal:
        price = prices.get(holding.symbol)
        return holding.quantity * (price if price is not None else holding.avg_cost)

    total_value = p.cash + sum(value_of(h) for h in p.holdings)
    holdings_by_symbol = {h.symbol: h for h in p.holdings}

    for d in decisions:
        session.add(
            Decision(
                portfolio_id=p.id,
                date=as_of,
                symbol=d.symbol,
                decision=d.decision.value,
                reasoning=d.reasoning,
            )
        )

        price = prices.get(d.symbol)
        if price is None:
            continue  # no price on file for this date, so no trade

        held = holdings_by_symbol.get(d.symbol)
        fill = executor.fill(
            cash=p.cash,
            total_value=total_value,
            position_pct=p.position_pct,
            position_quantity=held.quantity if held else Decimal(0),
            decision=d.decision,
            price=price,
        )
        if fill is None:
            continue

        realized = Decimal(0)
        if fill.side == "BUY":
            p.cash -= fill.amount
            if held is None:
                held = Holding(symbol=d.symbol, quantity=Decimal(0), avg_cost=Decimal(0))
                p.holdings.append(held)
                holdings_by_symbol[d.symbol] = held
            new_qty = held.quantity + fill.quantity
            held.avg_cost = (held.quantity * held.avg_cost + fill.amount) / new_qty
            held.quantity = new_qty
            watch_symbol(session, d.symbol, as_of)
        else:  # SELL closes the whole position
            realized = realized_pnl_on_sell(
                avg_cost=held.avg_cost, quantity=fill.quantity, price=fill.price, fee=Decimal(0)
            )
            p.cash += fill.amount
            p.holdings.remove(held)
            del holdings_by_symbol[d.symbol]

        session.add(
            Trade(
                portfolio_id=p.id,
                date=as_of,
                symbol=d.symbol,
                side=fill.side,
                quantity=fill.quantity,
                price=fill.price,
                amount=fill.amount,
                reason=d.reasoning,
                source="simulation",
                fee=Decimal(0),
                realized_pnl=realized,
            )
        )

    p.current_date = as_of
    p.last_error = None
    if as_of >= p.end_date:
        p.status = "completed"

    holdings_value = sum(value_of(h) for h in p.holdings)
    session.add(
        Snapshot(
            portfolio_id=p.id,
            date=as_of,
            cash=p.cash,
            holdings_value=holdings_value,
            total_value=p.cash + holdings_value,
        )
    )
    session.commit()
    return p


async def tick_all(session_factory, decision_client, price_provider) -> None:
    """Scheduler entry point: tick every active portfolio. One failure doesn't stop the rest."""
    with session_factory() as s:
        ids = [p.id for p in s.query(Portfolio).filter_by(status="active").all()]
    for pid in ids:
        with session_factory() as s:
            try:
                await tick(s, pid, decision_client, price_provider)
            except Exception:
                log.exception("tick failed for portfolio %s", pid)
