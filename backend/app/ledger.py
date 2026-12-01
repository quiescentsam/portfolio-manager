"""The transaction ledger. Holdings and cash are derived by replaying transactions in date order.

Pure: no database, no I/O. Money is Decimal. The rules here are the accounting for real portfolios.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

ZERO = Decimal(0)
TYPES = {
    "buy",
    "sell",
    "dividend",
    "interest",
    "fee",
    "deposit",
    "withdrawal",
    "transfer",
    "split",
    "conversion",
    "opening_balance",
}


class LedgerError(ValueError):
    """A transaction breaks the rules (over-sell, insufficient cash, bad input)."""


@dataclass(frozen=True)
class Tx:
    id: int
    type: str
    date: date
    seq: int = 0
    account_id: int = 1
    symbol: str | None = None
    currency: str = "CAD"
    quantity: Decimal | None = None
    price: Decimal | None = None
    fee: Decimal = ZERO
    amount: Decimal | None = None
    amount2: Decimal | None = None
    currency2: str | None = None
    to_account_id: int | None = None
    ratio: Decimal | None = None
    deleted: bool = False


@dataclass
class Position:
    quantity: Decimal
    avg_cost: Decimal


@dataclass
class LedgerState:
    holdings: dict[tuple[int, str], Position] = field(default_factory=dict)
    cash: dict[tuple[int, str], Decimal] = field(default_factory=dict)
    realized: dict[tuple[int, str], Decimal] = field(default_factory=dict)
    tx_realized: dict[int, Decimal] = field(default_factory=dict)  # realized gain per sell transaction id


def _need(value, name: str) -> Decimal:
    if value is None or value <= ZERO:
        raise LedgerError(f"{name} must be above zero")
    return value


def _add_cash(state: LedgerState, account: int, currency: str, delta: Decimal) -> None:
    state.cash[(account, currency)] = state.cash.get((account, currency), ZERO) + delta


def _apply(state: LedgerState, t: Tx) -> None:
    if t.type not in TYPES:
        raise LedgerError(f"unknown transaction type {t.type!r}")

    if t.type == "buy":
        qty = _need(t.quantity, "quantity")
        price = _need(t.price, "price")
        cost = qty * price + t.fee
        if state.cash.get((t.account_id, t.currency), ZERO) < cost:
            raise LedgerError(f"insufficient cash in {t.currency}: need {cost:.2f}")
        _add_cash(state, t.account_id, t.currency, -cost)
        key = (t.account_id, t.symbol)
        pos = state.holdings.get(key)
        if pos is None:
            state.holdings[key] = Position(qty, (qty * price + t.fee) / qty)
        else:
            new_qty = pos.quantity + qty
            pos.avg_cost = (pos.quantity * pos.avg_cost + qty * price + t.fee) / new_qty
            pos.quantity = new_qty
        return

    if t.type == "sell":
        qty = _need(t.quantity, "quantity")
        price = _need(t.price, "price")
        key = (t.account_id, t.symbol)
        pos = state.holdings.get(key)
        held = pos.quantity if pos else ZERO
        if qty > held:
            raise LedgerError(f"cannot sell {qty} {t.symbol}: holds {held}")
        gain = (price - pos.avg_cost) * qty - t.fee
        state.realized[key] = state.realized.get(key, ZERO) + gain
        state.tx_realized[t.id] = gain
        _add_cash(state, t.account_id, t.currency, qty * price - t.fee)
        pos.quantity = held - qty
        if pos.quantity == ZERO:
            del state.holdings[key]
        return

    if t.type == "split":
        ratio = _need(t.ratio, "ratio")
        for key in [k for k in state.holdings if k[1] == t.symbol]:
            pos = state.holdings[key]
            pos.quantity = pos.quantity * ratio
            pos.avg_cost = pos.avg_cost / ratio
        return

    if t.type in ("dividend", "interest", "deposit", "opening_balance"):
        _add_cash(state, t.account_id, t.currency, _need(t.amount, "amount"))
        return

    if t.type in ("fee", "withdrawal"):
        amount = _need(t.amount, "amount")
        if state.cash.get((t.account_id, t.currency), ZERO) < amount:
            raise LedgerError(f"insufficient cash in {t.currency} for this {t.type}")
        _add_cash(state, t.account_id, t.currency, -amount)
        return

    if t.type == "transfer":
        amount = _need(t.amount, "amount")
        if t.to_account_id is None:
            raise LedgerError("a transfer needs a destination account")
        if state.cash.get((t.account_id, t.currency), ZERO) < amount:
            raise LedgerError(f"insufficient cash in {t.currency} to transfer")
        _add_cash(state, t.account_id, t.currency, -amount)
        _add_cash(state, t.to_account_id, t.currency, amount)
        return

    if t.type == "conversion":
        amount = _need(t.amount, "amount")
        amount2 = _need(t.amount2, "converted amount")
        if not t.currency2 or t.currency2 == t.currency:
            raise LedgerError("a conversion needs two different currencies")
        if state.cash.get((t.account_id, t.currency), ZERO) < amount:
            raise LedgerError(f"insufficient {t.currency} to convert")
        _add_cash(state, t.account_id, t.currency, -amount)
        _add_cash(state, t.account_id, t.currency2, amount2)
        return


def replay(transactions: list[Tx]) -> LedgerState:
    """Apply live transactions in date order (then entry sequence, then id)."""
    state = LedgerState()
    live = [t for t in transactions if not t.deleted]
    for t in sorted(live, key=lambda t: (t.date, t.seq, t.id)):
        _apply(state, t)
        if any(v < ZERO for v in state.cash.values()):
            bad = next(k for k, v in state.cash.items() if v < ZERO)
            raise LedgerError(f"cash would go negative in {bad[1]} on {t.date}")
    return state
