from __future__ import annotations

import csv
import io
from contextlib import asynccontextmanager
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Literal

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator, model_validator
from sqlalchemy import select

from app.db import Base, make_engine, make_session_factory
from app.decision_client import DecisionClient, build_decision_client
from app.migrate import migrate_database
from app.models import Decision, Portfolio, Snapshot, Trade, WatchlistItem
from app.money import json_safe
from app.portfolio_math import benchmark_return, compute_metrics
from app.prices import CsvPriceProvider, PriceProvider
from app.security import LocalOnlyMiddleware, local_origins
from app.settings import Settings
from app.simulator import tick, tick_all
from app.symbols import normalize_stock_symbol
from app.trading import record_manual_trade
from app.valuation import value_holdings

BENCHMARK = "^GSPC"  # S&P 500 index price file: GSPC.csv


class PortfolioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: Literal["simulation", "real"] = "simulation"
    starting_cash: Decimal = Field(gt=0)
    start_date: date
    end_date: date | None = None
    position_pct: Decimal = Field(default=Decimal("0.10"), gt=0, le=1)
    universe: list[str] = Field(default_factory=list)

    @field_validator("universe")
    @classmethod
    def _stock_symbols(cls, v: list[str]) -> list[str]:
        return [normalize_stock_symbol(s) for s in v]

    @model_validator(mode="after")
    def _kind_rules(self):
        if self.kind == "simulation":
            if self.end_date is None:
                raise ValueError("simulation portfolios need an end_date")
            if self.end_date <= self.start_date:
                raise ValueError("end_date must be after start_date")
            if not self.universe:
                raise ValueError("simulation portfolios need at least one symbol in the universe")
        elif self.end_date is not None:
            raise ValueError("real portfolios do not have an end_date")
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
        return {"status": "ok"}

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
            "holdings_count": len(p.holdings),
            "last_error": p.last_error,
        }

    def realized_by_symbol(session, portfolio_id: int) -> dict[str, Decimal]:
        totals: dict[str, Decimal] = {}
        for t in session.execute(
            select(Trade).where(Trade.portfolio_id == portfolio_id, Trade.side == "SELL")
        ).scalars():
            totals[t.symbol] = totals.get(t.symbol, Decimal(0)) + t.realized_pnl
        return totals

    @app.post("/portfolios", status_code=201)
    def create_portfolio(body: PortfolioCreate) -> dict:
        with session_factory() as s:
            p = Portfolio(
                name=body.name,
                kind=body.kind,
                starting_cash=body.starting_cash,
                cash=body.starting_cash,
                start_date=body.start_date,
                end_date=body.end_date,
                current_date=body.start_date,
                position_pct=body.position_pct,
                universe=",".join(body.universe),
                status="active",
                last_error=None,
            )
            s.add(p)
            s.commit()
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

            values = value_holdings(s, p.holdings, p.id, p.current_date, price_provider)
            realized = realized_by_symbol(s, p.id)
            holdings_value = sum(v["value"] for v in values.values())
            total_value = p.cash + holdings_value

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
                    "value": p.cash,
                    "weight_pct": (p.cash / total_value * 100) if total_value > 0 else Decimal(0),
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
                price_provider.get_close(BENCHMARK, p.start_date),
                price_provider.get_close(BENCHMARK, p.current_date),
            )

            detail = summary(s, p)
            detail.update(
                {
                    "cash": p.cash,
                    "position_pct": p.position_pct,
                    "universe": p.universe_list,
                    "holdings": [
                        {
                            "symbol": h.symbol,
                            "quantity": h.quantity,
                            "avg_cost": h.avg_cost,
                            "price": values[h.symbol]["price"],
                            "value": values[h.symbol]["value"],
                            "unrealized_pnl": values[h.symbol]["unrealized_pnl"],
                            "realized_pnl": realized.get(h.symbol, Decimal(0)),
                        }
                        for h in sorted(p.holdings, key=lambda h: h.symbol)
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
                    "trades": [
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
                        for t in s.execute(select(Trade).where(Trade.portfolio_id == p.id).order_by(Trade.id)).scalars()
                    ],
                    "snapshots": [
                        {
                            "date": n.date.isoformat(),
                            "cash": n.cash,
                            "holdings_value": n.holdings_value,
                            "total_value": n.total_value,
                        }
                        for n in snapshots
                    ],
                }
            )
            return json_safe(detail)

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
            return json_safe({"id": t.id, "symbol": t.symbol, "side": t.side, "quantity": t.quantity, "price": t.price})

    @app.get("/portfolios/{portfolio_id}/export.csv")
    def export_csv(portfolio_id: int) -> Response:
        with session_factory() as s:
            if s.get(Portfolio, portfolio_id) is None:
                raise HTTPException(status_code=404, detail="Portfolio not found")
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(["section", "date", "symbol", "side", "quantity", "price", "amount", "fee", "realized_pnl"])
            for t in s.execute(
                select(Trade).where(Trade.portfolio_id == portfolio_id).order_by(Trade.date, Trade.id)
            ).scalars():
                writer.writerow(
                    [
                        "trade",
                        t.date.isoformat(),
                        t.symbol,
                        t.side,
                        t.quantity,
                        t.price,
                        t.amount,
                        t.fee,
                        t.realized_pnl,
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
            symbols = [w.symbol for w in s.execute(select(WatchlistItem).order_by(WatchlistItem.symbol)).scalars()]
        if not symbols:
            return []
        try:
            decisions = {d.symbol: d for d in await decision_client.get_decisions(as_of, symbols)}
        except Exception as exc:
            return [
                {"symbol": sym, "decision": None, "reasoning": None, "error": f"Decision service unavailable: {exc}"}
                for sym in symbols
            ]
        rows = []
        for sym in symbols:
            d = decisions.get(sym)
            if d is None:
                rows.append(
                    {
                        "symbol": sym,
                        "decision": None,
                        "reasoning": None,
                        "error": "No decision returned for this symbol",
                    }
                )
            else:
                rows.append({"symbol": sym, "decision": d.decision.value, "reasoning": d.reasoning, "error": None})
        return rows

    @app.post("/watchlist", status_code=201)
    def add_watch(body: WatchlistAdd) -> dict:
        with session_factory() as s:
            exists = s.execute(select(WatchlistItem).where(WatchlistItem.symbol == body.symbol)).scalar_one_or_none()
            if exists is None:
                s.add(WatchlistItem(symbol=body.symbol))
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
        backup_dir=settings.backup_dir,
    )
