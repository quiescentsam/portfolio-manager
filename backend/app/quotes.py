"""Scheduled price refresh.

One stored quote per symbol, shared by every portfolio that holds it. A symbol is refreshed at the
most frequent schedule of any portfolio holding it, so it is fetched once per due time, not once per
portfolio. Real portfolios get a snapshot for the day after their prices change.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Portfolio, SymbolQuote
from app.money import to_decimal
from app.portfolio_view import holdings_and_cash
from app.trading import _upsert_snapshot

# Minutes between refreshes. None means only when someone asks.
SCHEDULES: dict[str, int | None] = {"manual": None, "every_15_min": 15, "hourly": 60, "daily": 24 * 60}


class QuoteProvider(Protocol):
    def get_close(self, symbol: str, on: date) -> Decimal | None: ...


def held_symbols(session: Session, p: Portfolio) -> list[str]:
    holdings, _cash, _realized = holdings_and_cash(session, p)
    return sorted({h.symbol for h in holdings if h.quantity > 0})


def latest_quote(session: Session, symbol: str) -> SymbolQuote | None:
    return session.execute(
        select(SymbolQuote)
        .where(SymbolQuote.symbol == symbol)
        .order_by(SymbolQuote.as_of.desc(), SymbolQuote.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def refresh_plan(session: Session, portfolios: list[Portfolio]) -> dict[str, dict]:
    """symbol -> {"interval": minutes, "portfolios": [ids]}, for portfolios on a schedule other than manual.

    The interval is the smallest one among the portfolios holding the symbol.
    """
    plan: dict[str, dict] = {}
    for p in portfolios:
        minutes = SCHEDULES.get(p.price_refresh)
        if minutes is None:
            continue
        for symbol in held_symbols(session, p):
            entry = plan.setdefault(symbol, {"interval": minutes, "portfolios": []})
            entry["interval"] = min(entry["interval"], minutes)
            entry["portfolios"].append(p.id)
    return plan


def _run(session: Session, provider: QuoteProvider, now: datetime, plan: dict[str, dict], *, force: bool) -> dict:
    fetched: list[str] = []
    not_due: list[str] = []
    no_price: list[str] = []
    touched: set[int] = set()
    for symbol in sorted(plan):
        entry = plan[symbol]
        last = latest_quote(session, symbol)
        due = force or last is None or now - last.as_of >= timedelta(minutes=entry["interval"])
        if not due:
            not_due.append(symbol)
            continue
        close = provider.get_close(symbol, now.date())
        if close is None:
            no_price.append(symbol)
            continue
        session.add(SymbolQuote(symbol=symbol, as_of=now, close=to_decimal(close)))
        fetched.append(symbol)
        touched.update(entry["portfolios"])
    session.commit()

    snapshots: list[int] = []
    for pid in sorted(touched):
        p = session.get(Portfolio, pid)
        if p is not None and p.kind == "real":
            _upsert_snapshot(session, p, now.date(), provider)
            snapshots.append(pid)
    session.commit()
    return {"fetched": fetched, "not_due": not_due, "no_price": no_price, "snapshots": snapshots}


def refresh_scheduled(session: Session, provider: QuoteProvider, now: datetime) -> dict:
    """The scheduler's job: fetch every symbol that is due under its most frequent holder."""
    portfolios = session.execute(select(Portfolio)).scalars().all()
    return _run(session, provider, now, refresh_plan(session, portfolios), force=False)


def refresh_now(session: Session, provider: QuoteProvider, now: datetime, p: Portfolio) -> dict:
    """Fetch every symbol this portfolio holds, now, whatever its schedule."""
    plan = {symbol: {"interval": 0, "portfolios": [p.id]} for symbol in held_symbols(session, p)}
    return _run(session, provider, now, plan, force=True)


def quote_rows(session: Session, p: Portfolio) -> list[dict]:
    """Latest stored price for each symbol this portfolio holds, and when it is next due."""
    portfolios = session.execute(select(Portfolio)).scalars().all()
    plan = refresh_plan(session, portfolios)
    rows = []
    for symbol in held_symbols(session, p):
        entry = plan.get(symbol)
        quote = latest_quote(session, symbol)
        next_update = None
        if entry is not None and quote is not None:
            next_update = (quote.as_of + timedelta(minutes=entry["interval"])).isoformat()
        rows.append(
            {
                "symbol": symbol,
                "close": quote.close if quote else None,
                "as_of": quote.as_of.isoformat() if quote else None,
                "next_update": next_update,
                "interval_minutes": entry["interval"] if entry else None,
                "shared_with": len(set(entry["portfolios"])) if entry else 0,
            }
        )
    return rows
