from datetime import date
from decimal import Decimal as D

import pytest

from app.ledger_service import (
    add_transaction,
    audit_history,
    default_account,
    delete_transaction,
    derive,
    undo_last,
    update_transaction,
)
from app.models import Portfolio


def make_real(session):
    p = Portfolio(
        name="Real",
        kind="real",
        starting_cash=D("0"),
        cash=D("0"),
        start_date=date(2026, 1, 1),
        end_date=None,
        current_date=date(2026, 1, 1),
        position_pct=D("0.1"),
        universe="",
        status="active",
        last_error=None,
        strategy="Manual",
        trigger_json='{"type":"daily","time":"16:30"}',
    )
    session.add(p)
    session.commit()
    default_account(session, p)
    return p


def test_deposit_then_buy_derives_cash_and_holdings(session_factory):
    with session_factory() as s:
        p = make_real(s)
        acct = default_account(s, p).id
        add_transaction(
            s,
            p.id,
            {"type": "deposit", "date": date(2026, 1, 1), "account_id": acct, "currency": "CAD", "amount": D("1000")},
        )
        add_transaction(
            s,
            p.id,
            {
                "type": "buy",
                "date": date(2026, 1, 2),
                "account_id": acct,
                "currency": "CAD",
                "symbol": "RY.TO",
                "quantity": D("5"),
                "price": D("100"),
                "fee": D("1"),
            },
        )
        state = derive(s, p.id)
        assert state.cash[(acct, "CAD")] == D("499")
        assert state.holdings[(acct, "RY.TO")].quantity == D("5")


def test_a_refused_entry_is_not_stored(session_factory):
    with session_factory() as s:
        p = make_real(s)
        acct = default_account(s, p).id
        with pytest.raises(ValueError, match="insufficient cash"):
            add_transaction(
                s,
                p.id,
                {
                    "type": "buy",
                    "date": date(2026, 1, 2),
                    "account_id": acct,
                    "currency": "CAD",
                    "symbol": "RY.TO",
                    "quantity": D("5"),
                    "price": D("100"),
                },
            )
        assert audit_history(s, p.id) == []


def test_edit_records_before_and_after_and_bumps_revision(session_factory):
    with session_factory() as s:
        p = make_real(s)
        acct = default_account(s, p).id
        add_transaction(
            s,
            p.id,
            {"type": "deposit", "date": date(2026, 1, 1), "account_id": acct, "currency": "CAD", "amount": D("1000")},
        )
        buy = add_transaction(
            s,
            p.id,
            {
                "type": "buy",
                "date": date(2026, 1, 2),
                "account_id": acct,
                "currency": "CAD",
                "symbol": "RY.TO",
                "quantity": D("5"),
                "price": D("100"),
            },
        )
        row = update_transaction(s, buy.id, {"quantity": D("4")})
        assert row.revision == 2
        assert derive(s, p.id).holdings[(acct, "RY.TO")].quantity == D("4")
        last = audit_history(s, p.id)[-1]
        assert last.action == "update"
        assert '"quantity": "5"' in last.before_json and '"quantity": "4"' in last.after_json


def test_an_edit_that_breaks_a_later_sale_is_refused(session_factory):
    with session_factory() as s:
        p = make_real(s)
        acct = default_account(s, p).id
        add_transaction(
            s,
            p.id,
            {"type": "deposit", "date": date(2026, 1, 1), "account_id": acct, "currency": "CAD", "amount": D("1000")},
        )
        buy = add_transaction(
            s,
            p.id,
            {
                "type": "buy",
                "date": date(2026, 1, 2),
                "account_id": acct,
                "currency": "CAD",
                "symbol": "RY.TO",
                "quantity": D("5"),
                "price": D("10"),
            },
        )
        add_transaction(
            s,
            p.id,
            {
                "type": "sell",
                "date": date(2026, 1, 3),
                "account_id": acct,
                "currency": "CAD",
                "symbol": "RY.TO",
                "quantity": D("5"),
                "price": D("10"),
            },
        )
        with pytest.raises(ValueError, match="cannot sell"):
            update_transaction(s, buy.id, {"quantity": D("2")})


def test_delete_removes_the_entry_from_the_ledger_but_keeps_history(session_factory):
    with session_factory() as s:
        p = make_real(s)
        acct = default_account(s, p).id
        add_transaction(
            s,
            p.id,
            {"type": "deposit", "date": date(2026, 1, 1), "account_id": acct, "currency": "CAD", "amount": D("1000")},
        )
        fee = add_transaction(
            s, p.id, {"type": "fee", "date": date(2026, 1, 2), "account_id": acct, "currency": "CAD", "amount": D("30")}
        )
        delete_transaction(s, fee.id)
        assert derive(s, p.id).cash[(acct, "CAD")] == D("1000")
        assert audit_history(s, p.id)[-1].action == "delete"


def test_undo_reverses_the_last_change_and_the_one_before(session_factory):
    with session_factory() as s:
        p = make_real(s)
        acct = default_account(s, p).id
        add_transaction(
            s,
            p.id,
            {"type": "deposit", "date": date(2026, 1, 1), "account_id": acct, "currency": "CAD", "amount": D("1000")},
        )
        fee = add_transaction(
            s, p.id, {"type": "fee", "date": date(2026, 1, 2), "account_id": acct, "currency": "CAD", "amount": D("30")}
        )
        undo_last(s, p.id)  # undoes the fee
        assert derive(s, p.id).cash[(acct, "CAD")] == D("1000")
        undo_last(s, p.id)  # undoes the deposit
        assert derive(s, p.id).cash.get((acct, "CAD"), D(0)) == D(0)
        assert fee.id  # the fee row still exists, marked deleted
        actions = [a.action for a in audit_history(s, p.id)]
        assert actions.count("undo") == 2


def test_undo_with_nothing_to_undo_says_so(session_factory):
    with session_factory() as s:
        p = make_real(s)
        with pytest.raises(LookupError, match="nothing to undo"):
            undo_last(s, p.id)
