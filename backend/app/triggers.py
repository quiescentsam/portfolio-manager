"""Portfolio triggers: when a portfolio's cycle should run. Stored as JSON text.

Launch types: daily and weekly schedules, price-move and signal-change events, and webhook
events. Event triggers that need data we do not have yet are stored, not run.
"""

from __future__ import annotations

import json
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

TIME = r"^([01]\d|2[0-3]):[0-5]\d$"
Day = Literal["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


class DailyTrigger(BaseModel):
    type: Literal["daily"]
    time: str = Field(pattern=TIME)


class WeeklyTrigger(BaseModel):
    type: Literal["weekly"]
    day: Day
    time: str = Field(pattern=TIME)


class PriceTrigger(BaseModel):
    type: Literal["price"]
    pct: Decimal = Field(gt=0, le=100)


class SignalTrigger(BaseModel):
    type: Literal["signal"]


class WebhookTrigger(BaseModel):
    type: Literal["webhook"]
    description: str = Field(default="", max_length=200)


Trigger = Annotated[
    DailyTrigger | WeeklyTrigger | PriceTrigger | SignalTrigger | WebhookTrigger,
    Field(discriminator="type"),
]
_adapter: TypeAdapter = TypeAdapter(Trigger)

DEFAULT_TRIGGER = DailyTrigger(type="daily", time="16:30")


def parse_trigger(value):
    """Accept a trigger object, a dict, or JSON text. Raises ValueError or ValidationError."""
    if isinstance(value, str):
        value = json.loads(value)
    return _adapter.validate_python(value)


def dump_trigger(trigger) -> str:
    return json.dumps(_adapter.dump_python(trigger, mode="json"), separators=(",", ":"))


def trigger_json(trigger) -> dict:
    return _adapter.dump_python(trigger, mode="json")


def trigger_label(trigger) -> str:
    if isinstance(trigger, DailyTrigger):
        return f"Daily at {trigger.time}, after close"
    if isinstance(trigger, WeeklyTrigger):
        return f"Weekly, {trigger.day} at {trigger.time}"
    if isinstance(trigger, PriceTrigger):
        return f"Price move beyond {trigger.pct}% in a day"
    if isinstance(trigger, SignalTrigger):
        return "Decision or signal change"
    return f"Webhook: {trigger.description}" if trigger.description else "Webhook"
