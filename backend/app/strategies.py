"""Strategies: named settings a portfolio uses. The app does not generate signals from them."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class StrategyDefaults:
    name: str
    description: str
    position_pct: Decimal
    universe: list[str]


STRATEGIES: dict[str, StrategyDefaults] = {
    "Momentum": StrategyDefaults(
        "Momentum",
        "Simulated. Buys stocks the decision service favours; each buy is 10% of portfolio value.",
        Decimal("0.10"),
        ["AAPL", "RY.TO"],
    ),
    "Dividend growth": StrategyDefaults(
        "Dividend growth",
        "Real holdings. Long-term income holdings; trades recorded by hand.",
        Decimal("0.05"),
        ["RY.TO"],
    ),
    "Index core": StrategyDefaults(
        "Index core",
        "Real holdings. Broad market ETF held for the long term. Rebalancing is information only.",
        Decimal("0"),
        ["VFV.TO"],
    ),
    "Manual": StrategyDefaults(
        "Manual",
        "No preset settings. You choose the position size and universe.",
        Decimal("0.10"),
        [],
    ),
}


def strategy_defaults(name: str) -> StrategyDefaults:
    return STRATEGIES[name]  # KeyError for unknown names


def list_strategies() -> list[dict]:
    return [
        {"name": s.name, "description": s.description, "position_pct": float(s.position_pct), "universe": s.universe}
        for s in STRATEGIES.values()
    ]
