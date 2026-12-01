"""What a portfolio holds, what cash it has and what it realized.

Real portfolios: derived from the ledger. Simulated portfolios: the stored holdings and trades.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ledger import LedgerState
from app.ledger_service import derive
from app.models import LedgerTransaction, Portfolio, Trade

ZERO = Decimal(0)


@dataclass(frozen=True)
class HeldSymbol:
    symbol: str
    quantity: Decimal
    avg_cost: Decimal
    cost_cad: Decimal | None = None  # cost basis in CAD, for real portfolios


def derived_holdings(state: LedgerState) -> list[HeldSymbol]:
    """Holdings per symbol across accounts. Average cost is weighted by quantity."""
    totals: dict[str, tuple[Decimal, Decimal, Decimal]] = {}
    for (_acct, symbol), pos in state.holdings.items():
        qty, cost, cost_cad = totals.get(symbol, (ZERO, ZERO, ZERO))
        totals[symbol] = (qty + pos.quantity, cost + pos.quantity * pos.avg_cost, cost_cad + pos.cost_cad)
    return [
        HeldSymbol(sym, qty, cost / qty, cost_cad)
        for sym, (qty, cost, cost_cad) in sorted(totals.items())
        if qty > ZERO
    ]


def cash_by_currency(session: Session, p: Portfolio) -> dict[str, Decimal]:
    if p.kind == "real":
        state = derive(session, p.id)
        out: dict[str, Decimal] = {}
        for (_acct, ccy), amount in state.cash.items():
            out[ccy] = out.get(ccy, ZERO) + amount
        return out
    return {"CAD": p.cash}


def cash_cad(state: LedgerState) -> Decimal:
    return sum((v for (_a, ccy), v in state.cash.items() if ccy == "CAD"), ZERO)


def realized_by_symbol_from(state: LedgerState) -> dict[str, Decimal]:
    out: dict[str, Decimal] = {}
    for (_acct, sym), amount in state.realized.items():
        out[sym] = out.get(sym, ZERO) + amount
    return out


def holdings_and_cash(session: Session, p: Portfolio):
    """(holdings, cash in CAD, realized gain per symbol) for a portfolio."""
    if p.kind == "real":
        state = derive(session, p.id)
        return derived_holdings(state), cash_cad(state), realized_by_symbol_from(state)
    realized: dict[str, Decimal] = {}
    for t in session.execute(select(Trade).where(Trade.portfolio_id == p.id, Trade.side == "SELL")).scalars():
        realized[t.symbol] = realized.get(t.symbol, ZERO) + t.realized_pnl
    holdings = [HeldSymbol(h.symbol, h.quantity, h.avg_cost) for h in p.holdings]
    return holdings, p.cash, realized


def trades_for(session: Session, p: Portfolio) -> list[dict]:
    if p.kind == "real":
        state = derive(session, p.id)
        rows = session.execute(
            select(LedgerTransaction)
            .where(
                LedgerTransaction.portfolio_id == p.id,
                LedgerTransaction.deleted.is_(False),
                LedgerTransaction.type.in_(["buy", "sell"]),
            )
            .order_by(LedgerTransaction.date, LedgerTransaction.seq, LedgerTransaction.id)
        ).scalars()
        return [
            {
                "date": r.date.isoformat(),
                "symbol": r.symbol,
                "side": r.type.upper(),
                "quantity": r.quantity,
                "price": r.price,
                "amount": r.quantity * r.price,
                "fee": r.fee,
                "currency": r.currency,
                "realized_pnl": state.tx_realized.get(r.id, ZERO),
                "realized_cad": state.tx_realized_cad.get(r.id),
                "price_effect_cad": state.tx_price_effect_cad.get(r.id),
                "fx_effect_cad": state.tx_fx_effect_cad.get(r.id),
                "source": "manual",
                "reason": r.notes or "Recorded by you",
            }
            for r in rows
        ]
    rows = session.execute(select(Trade).where(Trade.portfolio_id == p.id).order_by(Trade.id)).scalars()
    return [
        {
            "date": t.date.isoformat(),
            "symbol": t.symbol,
            "side": t.side,
            "quantity": t.quantity,
            "price": t.price,
            "amount": t.amount,
            "fee": t.fee,
            "realized_pnl": t.realized_pnl,
            "source": t.source,
            "reason": t.reason,
        }
        for t in rows
    ]
