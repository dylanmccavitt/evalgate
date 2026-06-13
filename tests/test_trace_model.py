"""Tests for the discriminated-union event model."""

from __future__ import annotations

import pytest
from pydantic import TypeAdapter, ValidationError

from evalgate.trace import Event, ToolCall, Trajectory

_EVENT_ADAPTER: TypeAdapter[Event] = TypeAdapter(Event)


def test_discriminator_selects_the_right_model() -> None:
    event = _EVENT_ADAPTER.validate_python(
        {"type": "tool.call", "name": "get_equity_quotes", "args": {"symbol": "SPY"}}
    )
    assert isinstance(event, ToolCall)
    assert event.name == "get_equity_quotes"


def test_unknown_type_tag_is_rejected() -> None:
    with pytest.raises(ValidationError):
        _EVENT_ADAPTER.validate_python({"type": "not.a.real.event"})


def test_missing_required_field_is_rejected() -> None:
    # ``tool.call`` requires ``name``; omitting it must fail validation.
    with pytest.raises(ValidationError):
        _EVENT_ADAPTER.validate_python({"type": "tool.call"})


def test_run_start_requires_agent() -> None:
    with pytest.raises(ValidationError):
        Trajectory.model_validate({"events": [{"type": "run.start"}]})


def test_defaults_are_applied() -> None:
    call = ToolCall(name="x")
    assert call.type == "tool.call"
    assert call.args == {}
    assert call.id is None


def test_trajectory_validates_its_events_as_a_union() -> None:
    traj = Trajectory.model_validate(
        {
            "events": [
                {"type": "run.start", "agent": "a"},
                {"type": "run.end", "ok": True},
            ]
        }
    )
    assert [event.type for event in traj.events] == ["run.start", "run.end"]
