from datetime import date

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base
from app.models import Action, StockDecision


@pytest.fixture
def session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    yield factory
    engine.dispose()


class FakeDecisionClient:
    """Returns scripted decisions per (as_of date, symbol); raises if told to."""

    def __init__(self, script=None, fail=False):
        self.script = script or {}
        self.fail = fail
        self.calls = []

    async def get_decisions(self, as_of, symbols):
        self.calls.append((as_of, list(symbols)))
        if self.fail:
            raise RuntimeError("decision service down")
        out = []
        for s in symbols:
            action, reasoning = self.script.get((as_of.isoformat(), s), (Action.HOLD, "default hold"))
            out.append(StockDecision(symbol=s, decision=action, reasoning=reasoning))
        return out


class FakePriceProvider:
    def __init__(self, prices=None):
        self.prices = prices or {}

    def get_close(self, symbol, on):
        # Latest close on or before the day, like CsvPriceProvider.
        known = sorted(
            (date.fromisoformat(d), c)
            for (s, d), c in self.prices.items()
            if s == symbol and date.fromisoformat(d) <= on
        )
        return known[-1][1] if known else None

    def bars(self, symbol):
        return []

    def history(self, symbol):
        rows = [(date.fromisoformat(d), c) for (s, d), c in self.prices.items() if s == symbol]
        return sorted(rows)


@pytest.fixture
def fake_decisions():
    return FakeDecisionClient()


@pytest.fixture
def fake_prices():
    return FakePriceProvider()
