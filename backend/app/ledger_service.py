"""Writes to the ledger: add, edit, delete, undo and history. Every change is checked by replaying
the whole ledger, so a change that breaks any later entry is refused, and every change is audited.
"""

from __future__ import annotations

import json
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ledger import LedgerError, LedgerState, Tx, replay
from app.models import Account, AuditLog, LedgerTransaction, Portfolio
from app.watchlist import watch_symbol

EDITABLE = (
    "type",
    "date",
    "account_id",
    "to_account_id",
    "symbol",
    "currency",
    "quantity",
    "price",
    "fee",
    "amount",
    "amount2",
    "currency2",
    "ratio",
    "notes",
    "fx_rate",
)
COLUMNS = EDITABLE + ("id", "portfolio_id", "seq", "deleted", "revision")


def default_account(session: Session, portfolio: Portfolio) -> Account:
    existing = (
        session.execute(select(Account).where(Account.portfolio_id == portfolio.id).order_by(Account.id))
        .scalars()
        .first()
    )
    if existing:
        return existing
    acct = Account(portfolio_id=portfolio.id, name="Main", type="non-registered", institution=None, base_currency="CAD")
    session.add(acct)
    session.commit()
    return acct


def _to_tx(row: LedgerTransaction) -> Tx:
    return Tx(
        id=row.id,
        type=row.type,
        date=row.date,
        seq=row.seq,
        account_id=row.account_id,
        symbol=row.symbol,
        currency=row.currency,
        quantity=row.quantity,
        price=row.price,
        fee=row.fee or Decimal(0),
        amount=row.amount,
        amount2=row.amount2,
        currency2=row.currency2,
        to_account_id=row.to_account_id,
        ratio=row.ratio,
        fx_rate=row.fx_rate,
        deleted=row.deleted,
    )


def _rows(session: Session, portfolio_id: int) -> list[LedgerTransaction]:
    return list(
        session.execute(
            select(LedgerTransaction)
            .where(LedgerTransaction.portfolio_id == portfolio_id)
            .order_by(LedgerTransaction.id)
        ).scalars()
    )


def derive(session: Session, portfolio_id: int) -> LedgerState:
    """Holdings and cash for a portfolio, derived from its live transactions."""
    return replay([_to_tx(r) for r in _rows(session, portfolio_id)])


def _check(session: Session, portfolio_id: int, rows: list[LedgerTransaction]) -> None:
    try:
        replay([_to_tx(r) for r in rows])
    except LedgerError as exc:
        raise ValueError(str(exc)) from None


def _snapshot(row: LedgerTransaction) -> dict:
    out = {}
    for col in COLUMNS:
        value = getattr(row, col)
        if isinstance(value, Decimal):
            value = str(value)
        elif isinstance(value, date):
            value = value.isoformat()
        out[col] = value
    return out


def _audit(session: Session, portfolio_id: int, entity_id: int | None, action: str, before, after) -> None:
    session.add(
        AuditLog(
            portfolio_id=portfolio_id,
            entity="ledger_transaction",
            entity_id=entity_id,
            action=action,
            before_json=json.dumps(before, sort_keys=True) if before is not None else None,
            after_json=json.dumps(after, sort_keys=True) if after is not None else None,
            undone=False,
            at=datetime.now(UTC).replace(tzinfo=None),
        )
    )


def add_transaction(session: Session, portfolio_id: int, data: dict) -> LedgerTransaction:
    rows = _rows(session, portfolio_id)
    seq = max((r.seq for r in rows), default=0) + 1
    row = LedgerTransaction(portfolio_id=portfolio_id, seq=seq, deleted=False, revision=1, fee=Decimal(0))
    for key in EDITABLE:
        if key in data and data[key] is not None:
            setattr(row, key, data[key])
    if row.currency is None:
        row.currency = "CAD"
    session.add(row)
    session.flush()
    _check(session, portfolio_id, rows + [row])
    _audit(session, portfolio_id, row.id, "add", None, _snapshot(row))
    if row.type == "buy" and row.symbol:
        watch_symbol(session, row.symbol, row.date)
    portfolio = session.get(Portfolio, portfolio_id)
    if portfolio is not None and row.date > portfolio.current_date:
        portfolio.current_date = row.date  # the portfolio's latest recorded day
    session.commit()
    return row


def update_transaction(session: Session, tx_id: int, changes: dict) -> LedgerTransaction:
    row = session.get(LedgerTransaction, tx_id)
    if row is None or row.deleted:
        raise LookupError(f"transaction {tx_id} not found")
    before = _snapshot(row)
    for key in EDITABLE:
        if key in changes:
            setattr(row, key, changes[key])
    row.revision = (row.revision or 1) + 1
    session.flush()
    _check(session, row.portfolio_id, _rows(session, row.portfolio_id))
    _audit(session, row.portfolio_id, row.id, "update", before, _snapshot(row))
    if row.type == "buy" and row.symbol:
        watch_symbol(session, row.symbol, row.date)
    session.commit()
    return row


def delete_transaction(session: Session, tx_id: int) -> LedgerTransaction:
    row = session.get(LedgerTransaction, tx_id)
    if row is None or row.deleted:
        raise LookupError(f"transaction {tx_id} not found")
    before = _snapshot(row)
    row.deleted = True
    session.flush()
    _check(session, row.portfolio_id, _rows(session, row.portfolio_id))
    _audit(session, row.portfolio_id, row.id, "delete", before, _snapshot(row))
    session.commit()
    return row


def undo_last(session: Session, portfolio_id: int) -> AuditLog:
    """Reverse the most recent change that has not been undone. The undo itself is recorded."""
    entry = (
        session.execute(
            select(AuditLog)
            .where(
                AuditLog.portfolio_id == portfolio_id,
                AuditLog.undone.is_(False),
                AuditLog.action.in_(["add", "update", "delete"]),
            )
            .order_by(AuditLog.id.desc())
        )
        .scalars()
        .first()
    )
    if entry is None:
        raise LookupError("nothing to undo")
    row = session.get(LedgerTransaction, entry.entity_id)
    if row is None:
        raise LookupError("the transaction for that change no longer exists")

    if entry.action == "add":
        row.deleted = True
    elif entry.action == "delete":
        row.deleted = False
    else:
        restore = json.loads(entry.before_json)
        for key in EDITABLE:
            setattr(row, key, _from_text(key, restore.get(key)))
        row.revision = (row.revision or 1) + 1
    session.flush()
    _check(session, portfolio_id, _rows(session, portfolio_id))
    entry.undone = True
    _audit(session, portfolio_id, row.id, "undo", {"undid": entry.action, "entry": entry.id}, None)
    session.commit()
    return entry


def _from_text(key: str, value):
    if value is None:
        return None
    if key in ("quantity", "price", "fee", "amount", "amount2", "ratio", "fx_rate"):
        return Decimal(value)
    if key == "date":
        return date.fromisoformat(value)
    return value


def audit_history(session: Session, portfolio_id: int) -> list[AuditLog]:
    return list(
        session.execute(select(AuditLog).where(AuditLog.portfolio_id == portfolio_id).order_by(AuditLog.id)).scalars()
    )
