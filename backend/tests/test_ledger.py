from datetime import date
from decimal import Decimal as D

import pytest

from app.ledger import LedgerError, Tx, replay


def tx(id, type, on, **kw):
    base = dict(
        id=id,
        type=type,
        date=on,
        seq=0,
        account_id=1,
        symbol=None,
        currency="CAD",
        quantity=None,
        price=None,
        fee=D(0),
        amount=None,
        amount2=None,
        currency2=None,
        to_account_id=None,
        ratio=None,
    )
    base.update(kw)
    return Tx(**base)


def test_buy_then_partial_sell_realizes_gain_after_fee():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), amount=D("10000")),
        tx(2, "buy", date(2026, 1, 2), symbol="RY.TO", quantity=D("10"), price=D("10")),
        tx(3, "sell", date(2026, 1, 3), symbol="RY.TO", quantity=D("4"), price=D("12"), fee=D("2")),
    ]
    s = replay(txs)
    pos = s.holdings[(1, "RY.TO")]
    assert pos.quantity == D("6")
    assert pos.avg_cost == D("10")
    assert s.realized[(1, "RY.TO")] == D("6")  # (12 - 10) * 4 - 2
    assert s.cash[(1, "CAD")] == D("10000") - D("100") + D("48") - D("2")


def test_buy_fee_is_part_of_cost_basis_and_cash_debit():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), currency="USD", amount=D("2000")),
        tx(
            2,
            "buy",
            date(2026, 1, 2),
            symbol="AAPL",
            currency="USD",
            quantity=D("10"),
            price=D("100"),
            fee=D("5"),
            fx_rate=D("1.3"),
        ),
    ]
    s = replay(txs)
    assert s.holdings[(1, "AAPL")].avg_cost == D("100.5")
    assert s.cash[(1, "USD")] == D("995")


def test_split_multiplies_quantity_and_divides_average_cost():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), amount=D("5000")),
        tx(2, "buy", date(2026, 1, 2), symbol="NVDA", currency="CAD", quantity=D("10"), price=D("100")),
        tx(3, "split", date(2026, 1, 3), symbol="NVDA", ratio=D("10")),
    ]
    pos = replay(txs).holdings[(1, "NVDA")]
    assert pos.quantity == D("100")
    assert pos.avg_cost == D("10")


def test_dividend_and_fee_change_cash_only():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), amount=D("100")),
        tx(2, "dividend", date(2026, 1, 2), amount=D("20")),
        tx(3, "fee", date(2026, 1, 3), amount=D("5")),
    ]
    s = replay(txs)
    assert s.cash[(1, "CAD")] == D("115")
    assert s.holdings == {}


def test_conversion_moves_money_between_currencies_at_the_recorded_rate():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), currency="USD", amount=D("100")),
        tx(2, "conversion", date(2026, 1, 2), currency="USD", amount=D("100"), currency2="CAD", amount2=D("137")),
    ]
    s = replay(txs)
    assert s.cash[(1, "USD")] == D("0")
    assert s.cash[(1, "CAD")] == D("137")


def test_selling_more_than_held_is_refused():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), amount=D("1000")),
        tx(2, "buy", date(2026, 1, 2), symbol="RY.TO", quantity=D("5"), price=D("10")),
        tx(3, "sell", date(2026, 1, 3), symbol="RY.TO", quantity=D("6"), price=D("10")),
    ]
    with pytest.raises(LedgerError, match="holds 5"):
        replay(txs)


def test_backdated_sell_before_its_buy_is_refused_on_replay():
    # The sell is entered after the buy in time, but dated before it: the ledger orders by date.
    txs = [
        tx(1, "deposit", date(2026, 1, 1), amount=D("1000")),
        tx(2, "buy", date(2026, 1, 5), symbol="RY.TO", quantity=D("5"), price=D("10")),
        tx(3, "sell", date(2026, 1, 2), symbol="RY.TO", quantity=D("5"), price=D("10")),
    ]
    with pytest.raises(LedgerError):
        replay(txs)


def test_buying_without_cash_is_refused():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), amount=D("50")),
        tx(2, "buy", date(2026, 1, 2), symbol="RY.TO", quantity=D("10"), price=D("10")),
    ]
    with pytest.raises(LedgerError, match="insufficient cash"):
        replay(txs)


def test_transfer_moves_cash_between_accounts():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), account_id=1, amount=D("500")),
        tx(2, "transfer", date(2026, 1, 2), account_id=1, to_account_id=2, amount=D("200")),
    ]
    s = replay(txs)
    assert s.cash[(1, "CAD")] == D("300")
    assert s.cash[(2, "CAD")] == D("200")


def test_deleted_transactions_are_not_replayed():
    txs = [
        tx(1, "deposit", date(2026, 1, 1), amount=D("100")),
        tx(2, "fee", date(2026, 1, 2), amount=D("30"), deleted=True),
    ]
    assert replay(txs).cash[(1, "CAD")] == D("100")
