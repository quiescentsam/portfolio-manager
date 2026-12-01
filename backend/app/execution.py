"""Execution: turns a decision into a fill. The only place that knows how trades are sized.

SimulatedExecutor fills at the given price. A broker adapter can implement the
same `Executor` interface later without changing the simulator or the UI.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from app.models import Action


@dataclass(frozen=True)
class Fill:
    side: str  # "BUY" or "SELL"
    quantity: float
    price: float
    amount: float


class Executor(Protocol):
    def fill(
        self,
        *,
        cash: float,
        total_value: float,
        position_pct: float,
        position_quantity: float,
        decision: Action,
        price: float,
    ) -> Fill | None: ...


class SimulatedExecutor:
    """BUY: spend position_pct of total value (capped by cash) when not already held.
    SELL: close the whole position. HOLD or no-op cases return None."""

    def fill(
        self,
        *,
        cash: float,
        total_value: float,
        position_pct: float,
        position_quantity: float,
        decision: Action,
        price: float,
    ) -> Fill | None:
        if price <= 0:
            return None

        if decision == Action.BUY:
            if position_quantity > 0:
                return None
            spend = min(position_pct * total_value, cash)
            if spend <= 0:
                return None
            quantity = spend / price
            return Fill(side="BUY", quantity=quantity, price=price, amount=spend)

        if decision == Action.SELL:
            if position_quantity <= 0:
                return None
            return Fill(
                side="SELL",
                quantity=position_quantity,
                price=price,
                amount=position_quantity * price,
            )

        return None
