"""A portfolio's value in one currency on a day. Converts only with a stored rate; otherwise says what is missing."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.fx import rate_on_or_before
from app.ledger_service import derive
from app.models import Portfolio
from app.portfolio_view import derived_holdings
from app.valuation import latest_price

ZERO = Decimal(0)


def currency_of(symbol: str) -> str:
    return "CAD" if symbol.endswith(".TO") else "USD"


def totals(session, p: Portfolio, view: str, as_of: date, provider) -> dict:
    cash_by_ccy: dict[str, Decimal] = {}
    holdings = []
    if p.kind == "real":
        state = derive(session, p.id)
        for (_acct, ccy), amount in state.cash.items():
            cash_by_ccy[ccy] = cash_by_ccy.get(ccy, ZERO) + amount
        holdings = derived_holdings(state)
    else:
        cash_by_ccy["CAD"] = p.cash
        holdings = [h for h in _stored_holdings(p)]

    native: dict[str, Decimal] = {}
    for ccy, amount in cash_by_ccy.items():
        native[ccy] = native.get(ccy, ZERO) + amount
    for h in holdings:
        price = latest_price(session, p.id, h.symbol, as_of, provider) or h.avg_cost
        ccy = currency_of(h.symbol)
        native[ccy] = native.get(ccy, ZERO) + h.quantity * price
    native = {k: v for k, v in native.items() if v != ZERO}

    rate = rate_on_or_before(session, "USDCAD", as_of)
    fx = (
        None
        if rate is None
        else {"pair": "USDCAD", "rate": float(rate.rate), "date": rate.date.isoformat(), "source": rate.source}
    )
    cad = native.get("CAD", ZERO)
    usd = native.get("USD", ZERO)
    out = {
        "view": view,
        "as_of": as_of.isoformat(),
        "fx": fx,
        "needs_fx": False,
        "missing_rates": [],
        "total": None,
        "currency": view if view in ("CAD", "USD") else None,
        "parts": [{"currency": k, "amount": float(v)} for k, v in sorted(native.items())],
    }

    if view == "Native":
        return out
    if view == "CAD":
        if usd != ZERO and rate is None:
            out.update(needs_fx=True, missing_rates=["USDCAD"])
        else:
            out["total"] = float(cad + usd * (rate.rate if rate else ZERO))
        return out
    if view == "USD":
        if cad != ZERO and rate is None:
            out.update(needs_fx=True, missing_rates=["USDCAD"])
        else:
            out["total"] = float(usd + (cad / rate.rate if rate else ZERO))
        return out
    raise ValueError("view must be CAD, USD or Native")


def _stored_holdings(p: Portfolio):
    from app.portfolio_view import HeldSymbol

    return [HeldSymbol(h.symbol, h.quantity, h.avg_cost) for h in p.holdings]
