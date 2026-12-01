from decimal import Decimal

import pytest
from sqlalchemy import Column, Integer, MetaData, Table, create_engine, select
from sqlalchemy.orm import Session

from app.money import DecimalText, to_decimal


def test_float_input_uses_its_shortest_decimal_form():
    assert to_decimal(0.1) == Decimal("0.1")
    assert to_decimal(285.1) == Decimal("285.1")
    assert str(to_decimal(100000.0)) == "100000.0"


def test_string_and_int_inputs_are_exact():
    assert to_decimal("0.30") == Decimal("0.30")
    assert to_decimal(7) == Decimal("7")


def test_non_finite_values_are_refused():
    with pytest.raises(ValueError):
        to_decimal(float("nan"))
    with pytest.raises(ValueError):
        to_decimal(float("inf"))


def test_decimal_arithmetic_has_no_binary_float_error():
    assert Decimal("0.1") + Decimal("0.2") == Decimal("0.3")
    assert 0.1 + 0.2 != 0.3  # the reason money must not use float


def test_decimal_text_round_trips_exactly():
    md = MetaData()
    t = Table("t", md, Column("id", Integer, primary_key=True), Column("amt", DecimalText))
    engine = create_engine("sqlite://")
    md.create_all(engine)
    with Session(engine) as s:
        s.execute(t.insert().values(id=1, amt=Decimal("12345.678901234567")))
        s.commit()
        back = s.execute(select(t.c.amt).where(t.c.id == 1)).scalar_one()
    assert back == Decimal("12345.678901234567")
    assert isinstance(back, Decimal)
    raw = engine.connect().exec_driver_sql("select typeof(amt), amt from t").fetchone()
    assert raw == ("text", "12345.678901234567")


def test_decimal_text_stores_none_as_null():
    md = MetaData()
    t = Table("t", md, Column("id", Integer, primary_key=True), Column("amt", DecimalText, nullable=True))
    engine = create_engine("sqlite://")
    md.create_all(engine)
    with Session(engine) as s:
        s.execute(t.insert().values(id=1, amt=None))
        s.commit()
        assert s.execute(select(t.c.amt)).scalar_one() is None
