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
        fx_rate=None,
    )
    base.update(kw)
    return Tx(**base)


def test_usd_buy_is_costed_in_cad_at_the_rate_recorded_on_that_day():
    txs = [
        tx(1, "opening_balance", date(2026, 1, 1), currency="USD", amount=D("2000")),
        tx(
            2,
            "buy",
            date(2026, 1, 2),
            currency="USD",
            symbol="AAPL",
            quantity=D("10"),
            price=D("100"),
            fx_rate=D("1.30"),
        ),
    ]
    s = replay(txs)
    pos = s.holdings[(1, "AAPL")]
    assert pos.avg_cost == D("100")  # in USD
    assert pos.cost_cad == D("1300")  # 10 x 100 x 1.30


def test_sale_splits_the_cad_gain_into_price_and_currency_effects():
    txs = [
        tx(1, "opening_balance", date(2026, 1, 1), currency="USD", amount=D("2000")),
        tx(
            2,
            "buy",
            date(2026, 1, 2),
            currency="USD",
            symbol="AAPL",
            quantity=D("10"),
            price=D("100"),
            fx_rate=D("1.30"),
        ),
        tx(
            3,
            "sell",
            date(2026, 2, 1),
            currency="USD",
            symbol="AAPL",
            quantity=D("10"),
            price=D("120"),
            fx_rate=D("1.40"),
        ),
    ]
    s = replay(txs)
    assert s.tx_realized[3] == D("200")  # USD gain: (120 - 100) x 10
    assert s.tx_realized_cad[3] == D("380")  # CAD gain: 1680 proceeds - 1300 cost
    assert s.tx_price_effect_cad[3] == D("280")  # 200 USD gain at the sale rate
    assert s.tx_fx_effect_cad[3] == D("100")  # the rest: cost at the buy rate vs. the sale rate
    assert s.tx_price_effect_cad[3] + s.tx_fx_effect_cad[3] == s.tx_realized_cad[3]


def test_partial_sale_removes_cost_in_proportion():
    txs = [
        tx(1, "opening_balance", date(2026, 1, 1), currency="USD", amount=D("2000")),
        tx(
            2,
            "buy",
            date(2026, 1, 2),
            currency="USD",
            symbol="AAPL",
            quantity=D("10"),
            price=D("100"),
            fx_rate=D("1.30"),
        ),
        tx(
            3,
            "sell",
            date(2026, 2, 1),
            currency="USD",
            symbol="AAPL",
            quantity=D("4"),
            price=D("100"),
            fx_rate=D("1.30"),
        ),
    ]
    pos = replay(txs).holdings[(1, "AAPL")]
    assert pos.quantity == D("6")
    assert pos.cost_cad == D("780")  # 1300 x 6/10


def test_a_foreign_currency_trade_needs_an_fx_rate():
    txs = [
        tx(1, "opening_balance", date(2026, 1, 1), currency="USD", amount=D("2000")),
        tx(2, "buy", date(2026, 1, 2), currency="USD", symbol="AAPL", quantity=D("10"), price=D("100")),
    ]
    with pytest.raises(LedgerError, match="FX rate"):
        replay(txs)


def test_a_cad_trade_needs_no_fx_rate_and_costs_itself():
    txs = [
        tx(1, "opening_balance", date(2026, 1, 1), amount=D("2000")),
        tx(2, "buy", date(2026, 1, 2), symbol="RY.TO", quantity=D("10"), price=D("100")),
    ]
    assert replay(txs).holdings[(1, "RY.TO")].cost_cad == D("1000")


def test_conversion_keeps_both_amounts_and_the_rate_used():
    txs = [
        tx(1, "opening_balance", date(2026, 1, 1), currency="USD", amount=D("100")),
        tx(
            2,
            "conversion",
            date(2026, 1, 2),
            currency="USD",
            amount=D("100"),
            currency2="CAD",
            amount2=D("137"),
            fx_rate=D("1.37"),
        ),
    ]
    s = replay(txs)
    assert s.cash[(1, "CAD")] == D("137")
    assert s.cash[(1, "USD")] == D("0")
