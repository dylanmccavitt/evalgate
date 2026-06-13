"""JSONL round-trip and NDJSON-validity tests for the trajectory model."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from evalgate.trace import (
    ModelTurn,
    RunEnd,
    RunStart,
    ToolCall,
    ToolResult,
    Trajectory,
)


def _representative_trajectory() -> Trajectory:
    """A multi-event trajectory exercising every event type and a few extras."""
    ts = datetime(2026, 6, 12, 19, 45, tzinfo=UTC)
    return Trajectory(
        events=[
            RunStart(
                agent="rsi2-swing",
                ts=ts,
                metadata={"session_id": "abc-123", "model": "claude-sonnet-4"},
            ),
            ModelTurn(
                role="assistant",
                stop_reason="tool_use",
                model="claude-sonnet-4",
                text="Checking the quote first.",
            ),
            ToolCall(
                name="get_equity_quotes",
                args={"symbol": "SPY"},
                id="toolu_01",
            ),
            ToolResult(
                id="toolu_01",
                name="get_equity_quotes",
                ok=True,
                content=[{"type": "text", "text": "420.00"}],
            ),
            ToolCall(
                name="mcp__broker__place_equity_order",
                args={"symbol": "SPY", "side": "buy", "notional": 420.0, "dry_run": True},
                id="toolu_02",
            ),
            ToolResult(
                id="toolu_02",
                name="mcp__broker__place_equity_order",
                ok=False,
                content="rejected: dry_run",
                error="rejected: dry_run",
            ),
            RunEnd(ok=True, stop_reason="success"),
        ]
    )


def test_jsonl_roundtrip_is_lossless() -> None:
    traj = _representative_trajectory()
    restored = Trajectory.from_jsonl(traj.to_jsonl())
    assert restored == traj


def test_file_roundtrip_is_lossless(tmp_path) -> None:
    traj = _representative_trajectory()
    path = str(tmp_path / "trajectory.jsonl")
    traj.write_jsonl(path)
    assert Trajectory.read_jsonl(path) == traj


def test_extra_fields_survive_roundtrip() -> None:
    # Vendor-specific keys (the ``extra="allow"`` escape hatch) must persist.
    traj = Trajectory(
        events=[ModelTurn.model_validate({"role": "assistant", "usage": {"in": 10, "out": 4}})]
    )
    restored = Trajectory.from_jsonl(traj.to_jsonl())
    assert restored == traj
    assert restored.events[0].usage == {"in": 10, "out": 4}  # type: ignore[attr-defined]


def test_none_valued_extra_key_survives_roundtrip() -> None:
    # A None-valued vendor key must persist: pruning unset *declared* optionals
    # must not touch extras, or the lossless guarantee breaks.
    traj = Trajectory(events=[ModelTurn.model_validate({"role": "assistant", "custom": None})])
    restored = Trajectory.from_jsonl(traj.to_jsonl())
    assert restored == traj
    assert "custom" in restored.events[0].model_dump()
    assert restored.events[0].custom is None  # type: ignore[attr-defined]


def test_output_is_valid_ndjson() -> None:
    traj = _representative_trajectory()
    text = traj.to_jsonl()

    lines = text.splitlines()
    # One line per event, every line is standalone JSON, no trailing junk.
    assert len(lines) == len(traj.events)
    for line in lines:
        json.loads(line)
    assert text.endswith("\n")
    assert "\n\n" not in text


def test_blank_lines_are_ignored_on_parse() -> None:
    traj = _representative_trajectory()
    noisy = "\n" + traj.to_jsonl() + "\n  \n"
    assert Trajectory.from_jsonl(noisy) == traj
