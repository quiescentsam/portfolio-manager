"""Client for the separate decision service. This app never decides buy/sell itself.

Assumed contract (confirm against the real service):
    POST {DECISION_SERVICE_URL}/decisions
    request:  {"as_of": "YYYY-MM-DD", "symbols": ["AAPL", "MSFT"]}
    response: [{"symbol": "AAPL", "decision": "BUY|SELL|HOLD", "reasoning": "..."}]
"""

from __future__ import annotations

import os
from datetime import date
from typing import Protocol

import httpx

from app.models import Action, StockDecision


class DecisionClient(Protocol):
    async def get_decisions(self, as_of: date, symbols: list[str]) -> list[StockDecision]: ...


class StubDecisionClient:
    """Used when no decision service URL is configured. Always HOLD."""

    async def get_decisions(self, as_of: date, symbols: list[str]) -> list[StockDecision]:
        return [
            StockDecision(
                symbol=s,
                decision=Action.HOLD,
                reasoning="Stub: DECISION_SERVICE_URL is not configured.",
            )
            for s in symbols
        ]


class HttpDecisionClient:
    def __init__(self, base_url: str, timeout: float = 10.0, transport: httpx.AsyncBaseTransport | None = None):
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport

    async def get_decisions(self, as_of: date, symbols: list[str]) -> list[StockDecision]:
        if not symbols:
            return []
        async with httpx.AsyncClient(timeout=self._timeout, transport=self._transport) as client:
            resp = await client.post(
                f"{self._base_url}/decisions",
                json={"as_of": as_of.isoformat(), "symbols": symbols},
            )
            resp.raise_for_status()
            return [StockDecision.model_validate(item) for item in resp.json()]


def build_decision_client() -> DecisionClient:
    url = os.environ.get("DECISION_SERVICE_URL", "").strip()
    if url:
        return HttpDecisionClient(url)
    return StubDecisionClient()
