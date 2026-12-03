from __future__ import annotations

import csv
import io
import logging
import platform
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Literal

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.db import Base, make_engine, make_session_factory
from app.decision_client import DecisionClient, build_decision_client
from app.fx import save_rate
from app.ledger import TYPES as LEDGER_TYPES
from app.ledger import LedgerError
from app.ledger_service import (
    add_transaction,
    audit_history,
    default_account,
    delete_transaction,
    derive,
    undo_last,
    update_transaction,
)
from app.migrate import migrate_database
from app.models import (
    Account,
    AppSetting,
    AuditLog,
    Decision,
    FxRate,
    Holding,
    LedgerTransaction,
    Portfolio,
    Snapshot,
    Trade,
    WatchlistItem,
)
from app.money import json_safe
from app.portfolio_math import benchmark_return, compute_metrics
from app.portfolio_view import cash_by_currency, holdings_and_cash, trades_for
from app.prices import CsvPriceProvider, PriceProvider
from app.quotes import SCHEDULES, quote_rows, refresh_now, refresh_scheduled
from app.security import LocalOnlyMiddleware, local_origins
from app.settings import Settings
from app.simulator import tick, tick_all
from app.strategies import STRATEGIES, list_strategies, strategy_defaults
from app.symbols import normalize_stock_symbol
from app.totals import totals
from app.trading import record_manual_trade
from app.triggers import DEFAULT_TRIGGER, Trigger, dump_trigger, parse_trigger, trigger_json, trigger_label
from app.valuation import value_holdings
from app.watchlist import performance, price_series, watch_symbol
from app.wealthsimple import WealthsimpleError, import_holdings
from app.wealthsimple import preview as preview_holdings

log = logging.getLogger(__name__)

BENCHMARK = "^GSPC"  # default benchmark (S&P 500 price index); changed in Settings
BENCHMARK_PATTERN = r"^\^?[A-Z0-9.\-]{1,20}$"
EDITABLE_SETTINGS = ("benchmark", "base_currency")


def get_setting(session: Session, key: str, default: str) -> str:
    row = session.get(AppSetting, key)
    return row.value if row is not None else default


def set_setting(session: Session, key: str, value: str) -> None:
    row = session.get(AppSetting, key)
    if row is None:
        session.add(AppSetting(key=key, value=value))
    else:
        row.value = value
    session.commit()


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: Literal["simulation", "real"] = "simulation"
    starting_cash: Decimal = Field(gt=0)
    start_date: date
    end_date: date | None = None
    strategy: str = "Manual"
    trigger: Trigger | None = None
    position_pct: Decimal | None = None  # None: use the strategy's default
    universe: list[str] = Field(default_factory=list)

    @field_validator("universe")
    @classmethod
    def _stock_symbols(cls, v: list[str]) -> list[str]:
        return [normalize_stock_symbol(s) for s in v]

    @field_validator("strategy")
    @classmethod
    def _known_strategy(cls, v: str) -> str:
        if v not in STRATEGIES:
            raise ValueError(f"unknown strategy {v!r}")
        return v

    @field_validator("position_pct")
    @classmethod
    def _position_range(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and not (Decimal(0) <= v <= Decimal(1)):
            raise ValueError("position_pct must be between 0 and 1")
        return v

    @model_validator(mode="after")
    def _kind_rules(self):
        if self.kind == "simulation":
            if self.end_date is None:
                raise ValueError("simulation portfolios need an end_date")
            if self.end_date <= self.start_date:
                raise ValueError("end_date must be after start_date")
        elif self.end_date is not None:
            raise ValueError("real portfolios do not have an end_date")
        return self


class WealthsimpleCsv(BaseModel):
    csv: str = Field(min_length=10, max_length=2_000_000)


class WealthsimpleImport(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    csv: str = Field(min_length=10, max_length=2_000_000)


class PriceRefreshUpdate(BaseModel):
    schedule: Literal["manual", "every_15_min", "hourly", "daily"]


class SettingsUpdate(BaseModel):
    benchmark: str | None = Field(default=None, pattern=BENCHMARK_PATTERN)
    base_currency: Literal["CAD", "USD"] | None = None
    demo_mode: bool | None = None


class FxRateIn(BaseModel):
    pair: Literal["USDCAD"] = "USDCAD"
    date: date
    rate: Decimal = Field(gt=0)
    source: Literal["manual", "csv"] = "manual"


class AccountCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    type: str = Field(default="non-registered", max_length=30)
    institution: str | None = Field(default=None, max_length=120)
    base_currency: Literal["CAD", "USD"] = "CAD"


class TransactionCreate(BaseModel):
    type: str
    date: date
    account_id: int
    to_account_id: int | None = None
    symbol: str | None = None
    currency: Literal["CAD", "USD"] = "CAD"
    quantity: Decimal | None = None
    price: Decimal | None = None
    fee: Decimal = Field(default=Decimal(0), ge=0)
    amount: Decimal | None = None
    amount2: Decimal | None = None
    currency2: Literal["CAD", "USD"] | None = None
    ratio: Decimal | None = None
    fx_rate: Decimal | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=500)

    @field_validator("type")
    @classmethod
    def _known_type(cls, v: str) -> str:
        if v not in LEDGER_TYPES:
            raise ValueError(f"unknown transaction type {v!r}")
        return v

    @field_validator("symbol")
    @classmethod
    def _stock(cls, v: str | None) -> str | None:
        return None if v is None else normalize_stock_symbol(v)


class TransactionPatch(BaseModel):
    to_account_id: int | None = None
    symbol: str | None = None
    currency: Literal["CAD", "USD"] | None = None
    quantity: Decimal | None = None
    price: Decimal | None = None
    fee: Decimal | None = Field(default=None, ge=0)
    amount: Decimal | None = None
    amount2: Decimal | None = None
    currency2: Literal["CAD", "USD"] | None = None
    ratio: Decimal | None = None
    fx_rate: Decimal | None = Field(default=None, gt=0)
    notes: str | None = Field(default=None, max_length=500)
    txn_date: date | None = Field(default=None, alias="date")

    @field_validator("symbol")
    @classmethod
    def _stock(cls, v: str | None) -> str | None:
        return None if v is None else normalize_stock_symbol(v)


class CopyCreate(BaseModel):
    """A changed strategy or trigger always produces a copy. The original is never edited."""

    strategy: str | None = None
    trigger: Trigger | None = None

    @field_validator("strategy")
    @classmethod
    def _known_strategy(cls, v: str | None) -> str | None:
        if v is not None and v not in STRATEGIES:
            raise ValueError(f"unknown strategy {v!r}")
        return v

    @model_validator(mode="after")
    def _one_change(self):
        if self.strategy is None and self.trigger is None:
            raise ValueError("give a new strategy or a new trigger")
        return self


class TradeCreate(BaseModel):
    side: Literal["BUY", "SELL"]
    symbol: str
    quantity: Decimal = Field(gt=0)
    price: Decimal = Field(gt=0)
    fee: Decimal = Field(default=Decimal(0), ge=0)
    date: date


class WatchlistAdd(BaseModel):
    symbol: str

    @field_validator("symbol")
    @classmethod
    def _stock(cls, v: str) -> str:
        return normalize_stock_symbol(v)


def create_app(
    *,
    database_url: str,
    decision_client: DecisionClient,
    price_provider: PriceProvider,
    scheduler_enabled: bool,
    scheduler_interval_seconds: int = 3600,
    port: int = 8000,
    demo_mode: bool = False,
    frontend_dist: Path | None = None,
    backup_dir: Path | None = None,
) -> FastAPI:
    engine = make_engine(database_url)
    if database_url.startswith("sqlite:///") and ":memory:" not in database_url:
        # A file database is migrated; a backup is taken first whenever the schema changes.
        migrate_database(database_url, backup_dir or Path("data/backups"))
    else:
        Base.metadata.create_all(engine)  # in-memory databases (tests) use the current models
    session_factory = make_session_factory(engine)
    scheduler = AsyncIOScheduler()

    def refresh_job() -> None:
        # Checks every symbol against its most frequent holder's schedule; fetches only the ones that are due.
        with session_factory() as s:
            try:
                refresh_scheduled(s, price_provider, datetime.now())
            except Exception:
                log.exception("scheduled price refresh failed")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        if scheduler_enabled:
            scheduler.add_job(
                tick_all,
                "interval",
                seconds=scheduler_interval_seconds,
                args=[session_factory, decision_client, price_provider],
                id="tick_all",
                replace_existing=True,
            )
            scheduler.add_job(refresh_job, "interval", minutes=5, id="refresh_prices", replace_existing=True)
            scheduler.start()
        yield
        if scheduler.running:
            scheduler.shutdown(wait=False)

    app = FastAPI(title="Portfolio Manager", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    # Added last so it runs first: foreign hosts and cross-site requests are refused before anything else.
    app.add_middleware(LocalOnlyMiddleware, allowed_origins=local_origins(port))

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "os": platform.system(), "time": datetime.now().strftime("%H:%M:%S")}

    def latest_snapshot(session, portfolio: Portfolio) -> Snapshot | None:
        return session.execute(
            select(Snapshot)
            .where(Snapshot.portfolio_id == portfolio.id)
            .order_by(Snapshot.date.desc(), Snapshot.id.desc())
            .limit(1)
        ).scalar_one_or_none()

    def summary(session, p: Portfolio) -> dict:
        snap = latest_snapshot(session, p)
        total = snap.total_value if snap else p.starting_cash
        return {
            "id": p.id,
            "name": p.name,
            "kind": p.kind,
            "status": p.status,
            "starting_cash": p.starting_cash,
            "start_date": p.start_date.isoformat(),
            "end_date": p.end_date.isoformat() if p.end_date else None,
            "current_date": p.current_date.isoformat(),
            "total_value": total,
            "return_pct": (total / p.starting_cash - 1) * 100,
            "holdings_count": len(holdings_and_cash(session, p)[0]),
            "demo": p.is_demo,
            "last_error": p.last_error,
            "strategy": p.strategy,
            "trigger": trigger_json(parse_trigger(p.trigger_json)),
            "trigger_label": trigger_label(parse_trigger(p.trigger_json)),
            "parent_id": p.parent_id,
            "forked_on": p.forked_on.isoformat() if p.forked_on else None,
            "changed": p.changed,
        }

    @app.post("/portfolios", status_code=201)
    def create_portfolio(body: PortfolioCreate) -> dict:
        defaults = strategy_defaults(body.strategy)
        universe = body.universe or defaults.universe
        if body.kind == "simulation" and not universe:
            raise HTTPException(
                status_code=422, detail="simulation portfolios need at least one symbol in the universe"
            )
        with session_factory() as s:
            p = Portfolio(
                name=body.name,
                kind=body.kind,
                starting_cash=body.starting_cash,
                cash=body.starting_cash,
                start_date=body.start_date,
                end_date=body.end_date,
                current_date=body.start_date,
                position_pct=body.position_pct if body.position_pct is not None else defaults.position_pct,
                universe=",".join(universe),
                status="active",
                last_error=None,
                strategy=body.strategy,
                trigger_json=dump_trigger(body.trigger or DEFAULT_TRIGGER),
            )
            s.add(p)
            s.commit()
            if p.kind == "real":
                # Starting cash is the portfolio's opening balance, recorded in the ledger.
                acct = default_account(s, p)
                add_transaction(
                    s,
                    p.id,
                    {
                        "type": "opening_balance",
                        "date": body.start_date,
                        "account_id": acct.id,
                        "currency": "CAD",
                        "amount": body.starting_cash,
                    },
                )
            return json_safe(summary(s, p))

    def root_of(session, p: Portfolio) -> int:
        seen: set[int] = set()
        while p.parent_id is not None and p.id not in seen:
            seen.add(p.id)
            parent = session.get(Portfolio, p.parent_id)
            if parent is None:
                break
            p = parent
        return p.id

    @app.get("/securities/{symbol}/prices")
    def security_prices(symbol: str) -> dict:
        """Closing prices from the configured price source. Says plainly when there are none."""
        try:
            sym = normalize_stock_symbol(symbol)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        series = price_provider.history(sym)
        bars = price_provider.bars(sym)
        return json_safe(
            {
                "symbol": sym,
                "available": bool(series),
                "points": [{"date": d.isoformat(), "close": c} for d, c in series],
                "candles_available": bool(bars),
                "bars": [
                    {
                        "date": b["date"].isoformat(),
                        "open": b["open"],
                        "high": b["high"],
                        "low": b["low"],
                        "close": b["close"],
                    }
                    for b in bars
                ],
                "message": None
                if series
                else f"No price data for {sym}. Add data/prices/{sym}.csv, or connect a price provider (Phase 2e).",
            }
        )

    def _account_out(a: Account) -> dict:
        return {
            "id": a.id,
            "name": a.name,
            "type": a.type,
            "institution": a.institution,
            "base_currency": a.base_currency,
        }

    def _tx_out(t: LedgerTransaction) -> dict:
        return json_safe(
            {
                "id": t.id,
                "type": t.type,
                "date": t.date.isoformat(),
                "account_id": t.account_id,
                "to_account_id": t.to_account_id,
                "symbol": t.symbol,
                "currency": t.currency,
                "quantity": t.quantity,
                "price": t.price,
                "fee": t.fee,
                "amount": t.amount,
                "amount2": t.amount2,
                "currency2": t.currency2,
                "ratio": t.ratio,
                "fx_rate": t.fx_rate,
                "notes": t.notes,
                "revision": t.revision,
            }
        )

    @app.get("/portfolios/{portfolio_id}/accounts")
    def list_accounts(portfolio_id: int) -> list[dict]:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            default_account(s, p)
            rows = s.execute(select(Account).where(Account.portfolio_id == portfolio_id).order_by(Account.id)).scalars()
            return [_account_out(a) for a in rows]

    @app.post("/portfolios/{portfolio_id}/accounts", status_code=201)
    def create_account(portfolio_id: int, body: AccountCreate) -> dict:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            acct = Account(
                portfolio_id=portfolio_id,
                name=body.name,
                type=body.type,
                institution=body.institution,
                base_currency=body.base_currency,
            )
            s.add(acct)
            s.commit()
            return _account_out(acct)

    @app.get("/portfolios/{portfolio_id}/transactions")
    def list_transactions(portfolio_id: int) -> list[dict]:
        with session_factory() as s:
            rows = s.execute(
                select(LedgerTransaction)
                .where(LedgerTransaction.portfolio_id == portfolio_id, LedgerTransaction.deleted.is_(False))
                .order_by(LedgerTransaction.date, LedgerTransaction.seq, LedgerTransaction.id)
            ).scalars()
            return [_tx_out(t) for t in rows]

    @app.post("/portfolios/{portfolio_id}/transactions", status_code=201)
    def create_transaction(portfolio_id: int, body: TransactionCreate) -> dict:
        data = body.model_dump()
        with session_factory() as s:
            if s.get(Portfolio, portfolio_id) is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            try:
                row = add_transaction(s, portfolio_id, data)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
            return _tx_out(row)

    @app.patch("/transactions/{tx_id}")
    def patch_transaction(tx_id: int, body: TransactionPatch) -> dict:
        changes = body.model_dump(exclude_unset=True)
        if "txn_date" in changes:
            changes["date"] = changes.pop("txn_date")
        with session_factory() as s:
            try:
                row = update_transaction(s, tx_id, changes)
            except LookupError:
                raise HTTPException(status_code=404, detail="Transaction not found") from None
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
            return _tx_out(row)

    @app.delete("/transactions/{tx_id}", status_code=204)
    def remove_transaction(tx_id: int) -> None:
        with session_factory() as s:
            try:
                delete_transaction(s, tx_id)
            except LookupError:
                raise HTTPException(status_code=404, detail="Transaction not found") from None
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.post("/portfolios/{portfolio_id}/undo")
    def undo(portfolio_id: int) -> dict:
        with session_factory() as s:
            try:
                entry = undo_last(s, portfolio_id)
            except LookupError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from None
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
            return {"undone_entry": entry.id, "action": entry.action}

    @app.get("/portfolios/{portfolio_id}/history")
    def history(portfolio_id: int) -> list[dict]:
        with session_factory() as s:
            return [
                {"id": a.id, "action": a.action, "entity_id": a.entity_id, "undone": a.undone, "at": a.at.isoformat()}
                for a in audit_history(s, portfolio_id)
            ]

    @app.get("/fx-rates")
    def list_fx_rates() -> list[dict]:
        with session_factory() as s:
            rows = s.execute(select(FxRate).order_by(FxRate.pair, FxRate.date)).scalars()
            return json_safe(
                [{"pair": r.pair, "date": r.date.isoformat(), "rate": r.rate, "source": r.source} for r in rows]
            )

    @app.post("/fx-rates", status_code=201)
    def add_fx_rate(body: FxRateIn) -> dict:
        with session_factory() as s:
            row = save_rate(s, body.pair, body.date, body.rate, body.source)
            return json_safe({"pair": row.pair, "date": row.date.isoformat(), "rate": row.rate, "source": row.source})

    @app.get("/portfolios/{portfolio_id}/totals")
    def portfolio_totals_view(
        portfolio_id: int,
        view: Literal["CAD", "USD", "Native"] = "CAD",
        as_of: date | None = Query(default=None),
    ) -> dict:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            return json_safe(totals(s, p, view, as_of or date.today(), price_provider))

    @app.get("/portfolios/{portfolio_id}/ledger")
    def ledger_summary(portfolio_id: int) -> dict:
        """Holdings and cash derived from the ledger (the source of truth for real portfolios)."""
        with session_factory() as s:
            if s.get(Portfolio, portfolio_id) is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            try:
                state = derive(s, portfolio_id)
            except LedgerError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
            cash: dict[str, Decimal] = {}
            for (_acct, ccy), amount in state.cash.items():
                cash[ccy] = cash.get(ccy, Decimal(0)) + amount
            return json_safe(
                {
                    "cash": cash,
                    "holdings": [
                        {
                            "account_id": acct,
                            "symbol": sym,
                            "quantity": pos.quantity,
                            "avg_cost": pos.avg_cost,
                            "cost_cad": pos.cost_cad,
                        }
                        for (acct, sym), pos in sorted(state.holdings.items())
                    ],
                    "realized": [
                        {"account_id": acct, "symbol": sym, "realized_pnl": amount}
                        for (acct, sym), amount in sorted(state.realized.items())
                    ],
                }
            )

    def demo_on(session: Session) -> bool:
        """Demo mode lives in the database (switched in the UI). The environment only sets the starting value."""
        return get_setting(session, "demo_mode", "true" if demo_mode else "false") == "true"

    def load_samples(session: Session) -> list[dict]:
        if session.execute(select(Portfolio).where(Portfolio.is_demo.is_(True))).scalars().first() is not None:
            return []  # already loaded
        samples = [
            PortfolioCreate(
                name="Sample growth (demo)",
                kind="simulation",
                strategy="Momentum",
                starting_cash=Decimal(100000),
                start_date=date(2026, 1, 1),
                end_date=date(2026, 6, 30),
                universe=[],
            ),
            PortfolioCreate(
                name="Sample income (demo)",
                kind="real",
                strategy="Dividend growth",
                starting_cash=Decimal(50000),
                start_date=date(2026, 1, 1),
                universe=["RY.TO"],
            ),
        ]
        created = []
        for body in samples:
            summary_row = create_portfolio(body)
            p = session.get(Portfolio, summary_row["id"])
            p.is_demo = True
            session.commit()
            created.append({**summary_row, "demo": True})
        return created

    def remove_samples(session: Session) -> None:
        ids = [p.id for p in session.execute(select(Portfolio).where(Portfolio.is_demo.is_(True))).scalars()]
        if not ids:
            return
        for model in (LedgerTransaction, Account, Holding, Trade, Decision, Snapshot):
            session.execute(delete(model).where(model.portfolio_id.in_(ids)))
        session.execute(delete(AuditLog).where(AuditLog.portfolio_id.in_(ids)))
        session.execute(update(Portfolio).where(Portfolio.parent_id.in_(ids)).values(parent_id=None))
        session.execute(delete(Portfolio).where(Portfolio.id.in_(ids)))
        session.commit()

    @app.get("/settings")
    def read_settings() -> dict:
        with session_factory() as s:
            return {
                "benchmark": get_setting(s, "benchmark", BENCHMARK),
                "base_currency": get_setting(s, "base_currency", "CAD"),
                "editable": list(EDITABLE_SETTINGS),
                "demo_mode": demo_on(s),
                "scheduler_enabled": scheduler_enabled,
                "scheduler_interval_seconds": scheduler_interval_seconds,
            }

    @app.put("/settings")
    def write_settings(body: SettingsUpdate) -> dict:
        with session_factory() as s:
            if body.benchmark is not None:
                set_setting(s, "benchmark", body.benchmark)
            if body.base_currency is not None:
                set_setting(s, "base_currency", body.base_currency)
            if body.demo_mode is not None:
                set_setting(s, "demo_mode", "true" if body.demo_mode else "false")
                if body.demo_mode:
                    load_samples(s)
                else:
                    remove_samples(s)
        return read_settings()

    @app.post("/demo/sample-portfolios", status_code=201)
    def create_samples() -> list[dict]:
        with session_factory() as s:
            if not demo_on(s):
                raise HTTPException(status_code=403, detail="Demo mode is off. Turn it on in Settings.")
            return load_samples(s)

    @app.delete("/demo/sample-portfolios", status_code=204)
    def delete_samples() -> None:
        with session_factory() as s:
            if not demo_on(s):
                raise HTTPException(status_code=403, detail="Demo mode is off. Turn it on in Settings.")
            remove_samples(s)
        return None

    @app.get("/strategies")
    def strategies() -> list[dict]:
        return list_strategies()

    @app.get("/portfolios/{portfolio_id}/family")
    def family(portfolio_id: int) -> list[dict]:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            root = root_of(s, p)
            members = [
                x for x in s.execute(select(Portfolio).order_by(Portfolio.id)).scalars() if root_of(s, x) == root
            ]
            return json_safe([summary(s, x) for x in members])

    @app.post("/portfolios/{portfolio_id}/copies", status_code=201)
    def create_copy(portfolio_id: int, body: CopyCreate) -> dict:
        with session_factory() as s:
            src = s.get(Portfolio, portfolio_id)
            if src is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            fork_date = src.current_date
            src_holdings, src_cash, _ = holdings_and_cash(s, src)
            values = value_holdings(s, src_holdings, src.id, fork_date, price_provider)
            total = src_cash + sum((v["value"] for v in values.values()), Decimal(0))

            new_strategy = body.strategy if body.strategy is not None else src.strategy
            defaults = strategy_defaults(new_strategy)
            old_trigger = parse_trigger(src.trigger_json)
            new_trigger = body.trigger if body.trigger is not None else old_trigger
            new_trigger_json = dump_trigger(new_trigger)

            changed_parts = []
            if body.strategy is not None and body.strategy != src.strategy:
                changed_parts.append(f"strategy {src.strategy} → {body.strategy}")
            if new_trigger_json != src.trigger_json:
                changed_parts.append(f"trigger {trigger_label(old_trigger)} → {trigger_label(new_trigger)}")
            if not changed_parts:
                raise HTTPException(status_code=422, detail="Choose a different strategy or trigger")

            end = src.end_date if src.kind == "simulation" else fork_date + timedelta(days=365)
            if end is None or end <= fork_date:
                raise HTTPException(status_code=422, detail="The copy would end before it starts")
            universe = ",".join(defaults.universe) if body.strategy is not None and defaults.universe else src.universe
            if not universe:
                raise HTTPException(status_code=422, detail="Simulated copies need at least one symbol in the universe")

            copy = Portfolio(
                name=f"{src.name} (copy)",
                kind="simulation",
                strategy=new_strategy,
                trigger_json=new_trigger_json,
                starting_cash=total,
                cash=src_cash,
                start_date=fork_date,
                end_date=end,
                current_date=fork_date,
                position_pct=defaults.position_pct if body.strategy is not None else src.position_pct,
                universe=universe,
                status="active",
                last_error=None,
                parent_id=src.id,
                forked_on=fork_date,
                changed=", ".join(changed_parts),
            )
            copy.holdings = [Holding(symbol=h.symbol, quantity=h.quantity, avg_cost=h.avg_cost) for h in src_holdings]
            s.add(copy)
            s.commit()
            return json_safe(summary(s, copy))

    @app.post("/portfolios/import/wealthsimple/preview")
    def preview_wealthsimple(body: WealthsimpleCsv) -> dict:
        try:
            return preview_holdings(body.csv)
        except WealthsimpleError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None

    @app.post("/portfolios/import/wealthsimple", status_code=201)
    def create_from_wealthsimple(body: WealthsimpleImport) -> dict:
        with session_factory() as s:
            try:
                p = import_holdings(s, body.name.strip(), body.csv)
            except WealthsimpleError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
            return json_safe(summary(s, p))

    @app.get("/portfolios")
    def list_portfolios() -> list[dict]:
        with session_factory() as s:
            portfolios = s.execute(select(Portfolio).order_by(Portfolio.id)).scalars().all()
            return json_safe([summary(s, p) for p in portfolios])

    @app.get("/portfolios/{portfolio_id}")
    def get_portfolio(portfolio_id: int) -> dict:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")

            holdings, cash, realized = holdings_and_cash(s, p)
            # Real portfolios are valued today, using the latest stored prices. current_date is the last ledger day.
            value_date = date.today() if p.kind == "real" else p.current_date
            values = value_holdings(s, holdings, p.id, value_date, price_provider)
            holdings_value = sum(v["value"] for v in values.values())
            total_value = cash + holdings_value

            allocation = [
                {
                    "symbol": sym,
                    "value": v["value"],
                    "weight_pct": (v["value"] / total_value * 100) if total_value > 0 else Decimal(0),
                }
                for sym, v in sorted(values.items())
            ]
            allocation.append(
                {
                    "symbol": "CASH",
                    "value": cash,
                    "weight_pct": (cash / total_value * 100) if total_value > 0 else Decimal(0),
                }
            )

            snapshots = (
                s.execute(select(Snapshot).where(Snapshot.portfolio_id == p.id).order_by(Snapshot.date, Snapshot.id))
                .scalars()
                .all()
            )
            series = [(n.date, n.total_value) for n in snapshots]
            metrics = compute_metrics(series, p.starting_cash)
            metrics["benchmark_return_pct"] = benchmark_return(
                price_provider.get_close(get_setting(s, "benchmark", BENCHMARK), p.start_date),
                price_provider.get_close(get_setting(s, "benchmark", BENCHMARK), p.current_date),
            )

            detail = summary(s, p)
            detail.update(
                {
                    "cash": cash,
                    "position_pct": p.position_pct,
                    "universe": p.universe_list,
                    "holdings": [
                        {
                            "symbol": h.symbol,
                            "quantity": h.quantity,
                            "avg_cost": h.avg_cost,
                            "cost_cad": h.cost_cad,
                            "price": values[h.symbol]["price"],
                            "value": values[h.symbol]["value"],
                            "unrealized_pnl": values[h.symbol]["unrealized_pnl"],
                            "realized_pnl": realized.get(h.symbol, Decimal(0)),
                        }
                        for h in sorted(holdings, key=lambda h: h.symbol)
                    ],
                    "allocation": allocation,
                    "metrics": metrics,
                    "decisions": [
                        {
                            "date": d.date.isoformat(),
                            "symbol": d.symbol,
                            "decision": d.decision,
                            "reasoning": d.reasoning,
                        }
                        for d in s.execute(
                            select(Decision).where(Decision.portfolio_id == p.id).order_by(Decision.id)
                        ).scalars()
                    ],
                    "trades": trades_for(s, p),
                    "cash_by_currency": {k: v for k, v in cash_by_currency(s, p).items()},
                    "snapshots": [
                        {
                            "date": n.date.isoformat(),
                            "cash": n.cash,
                            "holdings_value": n.holdings_value,
                            "total_value": n.total_value,
                        }
                        for n in snapshots
                    ],
                    "price_refresh": p.price_refresh,
                    "quotes": quote_rows(s, p),
                }
            )
            return json_safe(detail)

    @app.patch("/portfolios/{portfolio_id}/price-refresh")
    def set_price_refresh(portfolio_id: int, body: PriceRefreshUpdate) -> dict:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            p.price_refresh = body.schedule
            s.commit()
            return {"price_refresh": body.schedule, "minutes": SCHEDULES[body.schedule]}

    @app.post("/portfolios/{portfolio_id}/refresh-prices")
    def refresh_portfolio_prices(portfolio_id: int) -> dict:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            return json_safe(refresh_now(s, price_provider, datetime.now(), p))

    @app.post("/portfolios/{portfolio_id}/tick")
    async def manual_tick(portfolio_id: int) -> dict:
        with session_factory() as s:
            try:
                await tick(s, portfolio_id, decision_client, price_provider)
            except LookupError:
                raise HTTPException(status_code=404, detail="Portfolio not found") from None
        return get_portfolio(portfolio_id)

    @app.post("/portfolios/{portfolio_id}/trades", status_code=201)
    def add_trade(portfolio_id: int, body: TradeCreate) -> dict:
        with session_factory() as s:
            try:
                t = record_manual_trade(
                    s,
                    portfolio_id,
                    side=body.side,
                    symbol=body.symbol,
                    quantity=body.quantity,
                    price=body.price,
                    fee=body.fee,
                    on=body.date,
                    price_provider=price_provider,
                )
            except LookupError:
                raise HTTPException(status_code=404, detail="Portfolio not found") from None
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from None
            return json_safe(
                {"id": t.id, "symbol": t.symbol, "side": t.type.upper(), "quantity": t.quantity, "price": t.price}
            )

    @app.get("/portfolios/{portfolio_id}/export.csv")
    def export_csv(portfolio_id: int) -> Response:
        with session_factory() as s:
            p = s.get(Portfolio, portfolio_id)
            if p is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["section", "date", "symbol", "side", "quantity", "price", "amount", "fee", "realized_pnl"])
            for t in trades_for(s, p):
                writer.writerow(
                    [
                        "trade",
                        t["date"],
                        t["symbol"],
                        t["side"],
                        t["quantity"],
                        t["price"],
                        t["amount"],
                        t["fee"],
                        t["realized_pnl"],
                    ]
                )
            for n in s.execute(
                select(Snapshot).where(Snapshot.portfolio_id == portfolio_id).order_by(Snapshot.date)
            ).scalars():
                # For snapshot rows the total value is written in the amount column.
                writer.writerow(["snapshot", n.date.isoformat(), "", "", "", "", n.total_value, "", ""])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="portfolio-{portfolio_id}.csv"'},
        )

    @app.get("/watchlist")
    async def get_watchlist(as_of: date | None = Query(default=None)) -> list[dict]:
        as_of = as_of or date.today()
        with session_factory() as s:
            items = s.execute(select(WatchlistItem).order_by(WatchlistItem.symbol)).scalars().all()
            rows = [
                {
                    "symbol": it.symbol,
                    "added_on": it.added_on.isoformat() if it.added_on else None,
                    **performance(price_series(s, it.symbol, price_provider), it.added_on),
                }
                for it in items
            ]
        if not rows:
            return []
        symbols = [r["symbol"] for r in rows]
        try:
            decisions = {d.symbol: d for d in await decision_client.get_decisions(as_of, symbols)}
            decision_error = None
        except Exception as exc:
            decisions = {}
            decision_error = f"Decision service unavailable: {exc}"
        for r in rows:
            d = decisions.get(r["symbol"])
            r["decision"] = d.decision.value if d else None
            r["reasoning"] = d.reasoning if d else None
            if decision_error:
                r["error"] = decision_error
            elif d is None:
                r["error"] = "No decision returned for this symbol"
            else:
                r["error"] = None
        return json_safe(rows)

    @app.post("/watchlist", status_code=201)
    def add_watch(body: WatchlistAdd) -> dict:
        with session_factory() as s:
            watch_symbol(s, body.symbol, date.today())
            s.commit()
        return {"symbol": body.symbol}

    @app.delete("/watchlist/{symbol}", status_code=204)
    def remove_watch(symbol: str) -> None:
        sym = normalize_stock_symbol(symbol)
        with session_factory() as s:
            item = s.execute(select(WatchlistItem).where(WatchlistItem.symbol == sym)).scalar_one_or_none()
            if item is None:
                raise HTTPException(status_code=404, detail=f"{sym} is not on the watchlist")
            s.delete(item)
            s.commit()

    # Serve the built frontend from the same origin, if it has been built.
    # Mounted last so API routes take precedence.
    if frontend_dist is not None and (frontend_dist / "index.html").exists():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

    return app


def create_default_app() -> FastAPI:
    """Entry point for uvicorn: configuration comes from environment variables (see .env.example)."""
    settings = Settings.from_env()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return create_app(
        database_url=settings.database_url,
        decision_client=build_decision_client(),
        price_provider=CsvPriceProvider(settings.price_data_dir),
        scheduler_enabled=settings.scheduler_enabled,
        scheduler_interval_seconds=settings.scheduler_interval_seconds,
        port=settings.port,
        frontend_dist=settings.frontend_dist,
        demo_mode=settings.demo_mode,
        backup_dir=settings.backup_dir,
    )
