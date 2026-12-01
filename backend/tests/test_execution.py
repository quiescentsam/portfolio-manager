from app.execution import SimulatedExecutor
from app.models import Action


def fill(decision, *, cash=10_000.0, total=10_000.0, pct=0.10, held=0.0, price=50.0):
    return SimulatedExecutor().fill(
        cash=cash,
        total_value=total,
        position_pct=pct,
        position_quantity=held,
        decision=decision,
        price=price,
    )


def test_buy_spends_position_pct_of_total_value():
    f = fill(Action.BUY)
    assert f is not None
    assert f.side == "BUY"
    assert f.quantity == 20.0  # 10% of 10_000 at 50
    assert f.amount == 1_000.0


def test_buy_is_capped_by_available_cash():
    f = fill(Action.BUY, cash=300.0)
    assert f is not None
    assert f.amount == 300.0
    assert f.quantity == 6.0


def test_buy_when_already_held_does_nothing():
    assert fill(Action.BUY, held=5.0) is None


def test_sell_closes_whole_position():
    f = fill(Action.SELL, held=7.5, price=40.0)
    assert f is not None
    assert f.side == "SELL"
    assert f.quantity == 7.5
    assert f.amount == 300.0


def test_sell_without_position_does_nothing():
    assert fill(Action.SELL, held=0.0) is None


def test_hold_does_nothing():
    assert fill(Action.HOLD, held=3.0) is None


def test_buy_with_no_cash_does_nothing():
    assert fill(Action.BUY, cash=0.0) is None
