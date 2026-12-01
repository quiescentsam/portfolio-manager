import pytest
from pydantic import ValidationError

from app.strategies import STRATEGIES, strategy_defaults
from app.triggers import parse_trigger, trigger_label


def test_trigger_types_parse_and_label():
    assert trigger_label(parse_trigger('{"type":"daily","time":"16:30"}')) == "Daily at 16:30, after close"
    assert trigger_label(parse_trigger('{"type":"weekly","day":"Fri","time":"16:30"}')) == "Weekly, Fri at 16:30"
    assert trigger_label(parse_trigger('{"type":"price","pct":"3"}')) == "Price move beyond 3% in a day"
    assert trigger_label(parse_trigger('{"type":"signal"}')) == "Decision or signal change"
    assert trigger_label(parse_trigger('{"type":"webhook","description":"earnings"}')) == "Webhook: earnings"


@pytest.mark.parametrize(
    "text",
    [
        '{"type":"cron"}',
        '{"type":"daily","time":"25:00"}',
        '{"type":"weekly","day":"Funday","time":"16:30"}',
        '{"type":"price","pct":"0"}',
        '{"type":"webhook","description":"x"*300}',
        "not json",
    ],
)
def test_invalid_triggers_are_refused(text):
    with pytest.raises((ValidationError, ValueError)):
        parse_trigger(text)


def test_strategy_catalog_has_defaults():
    assert "Momentum" in STRATEGIES
    d = strategy_defaults("Momentum")
    assert float(d.position_pct) == pytest.approx(0.10) and d.universe == ["AAPL", "RY.TO"]
    with pytest.raises(KeyError):
        strategy_defaults("Unknown")
