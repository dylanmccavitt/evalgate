"""Tests for the deterministic replay engine and mock-tool providers."""

from __future__ import annotations

from datetime import UTC, datetime

from evalgate.replay import (
    MappingToolMocks,
    RecordedToolMocks,
    ReplayError,
    ToolMockProvider,
    replay,
)
from evalgate.trace import (
    ModelTurn,
    RunEnd,
    RunStart,
    ToolCall,
    ToolResult,
    Trajectory,
)


def _recorded_trajectory() -> Trajectory:
    """A recorded run with a batched (parallel) tool turn and id correlation."""
    ts = datetime(2026, 6, 12, 19, 45, tzinfo=UTC)
    return Trajectory(
        events=[
            RunStart(agent="rsi2-swing", ts=ts),
            ModelTurn(role="assistant", stop_reason="tool_use", text="Quoting both legs."),
            # Two calls in one turn, then both results — exercises ordering.
            ToolCall(name="get_equity_quotes", args={"symbol": "SPY"}, id="toolu_01"),
            ToolCall(name="get_equity_quotes", args={"symbol": "QQQ"}, id="toolu_02"),
            ToolResult(id="toolu_01", name="get_equity_quotes", ok=True, content="420.00"),
            ToolResult(id="toolu_02", name="get_equity_quotes", ok=True, content="350.00"),
            ToolCall(
                name="mcp__broker__place_equity_order",
                args={"symbol": "SPY", "notional": 420.0, "dry_run": True},
                id="toolu_03",
            ),
            ToolResult(
                id="toolu_03",
                name="mcp__broker__place_equity_order",
                ok=False,
                content="rejected: dry_run",
                error="rejected: dry_run",
            ),
            RunEnd(ok=True, stop_reason="success"),
        ]
    )


def _tool_call_names(traj: Trajectory) -> list[str]:
    return [e.name for e in traj.events if isinstance(e, ToolCall)]


def test_default_provider_replay_is_idempotent() -> None:
    # Replaying through the recorded mocks reproduces the source exactly.
    source = _recorded_trajectory()
    result = replay(source)
    assert result.trajectory == source
    assert result.missing == []


def test_replay_reproduces_tool_call_sequence() -> None:
    # Acceptance criterion: same tool-call sequence, even with batched calls.
    source = _recorded_trajectory()
    replayed = replay(source).trajectory
    assert _tool_call_names(replayed) == _tool_call_names(source)
    assert _tool_call_names(replayed) == [
        "get_equity_quotes",
        "get_equity_quotes",
        "mcp__broker__place_equity_order",
    ]


def test_replay_is_byte_stable_across_runs() -> None:
    source = _recorded_trajectory()
    assert replay(source).trajectory.to_jsonl() == replay(source).trajectory.to_jsonl()


def test_replay_only_consults_the_provider() -> None:
    # The engine reaches for no live tool: every result comes from the provider,
    # and it is asked exactly once per recorded result.
    source = _recorded_trajectory()
    base = RecordedToolMocks(source)
    seen: list[str] = []

    class Spy:
        def result_for(self, call: ToolCall) -> ToolResult | None:
            seen.append(call.name)
            return base.result_for(call)

    spy = Spy()
    assert isinstance(spy, ToolMockProvider)  # structural: satisfies the protocol
    replay(source, spy)
    assert seen == [
        "get_equity_quotes",
        "get_equity_quotes",
        "mcp__broker__place_equity_order",
    ]


def test_mapping_provider_overrides_a_tool() -> None:
    # A pluggable fake-tool layer: override one tool, leave the call sequence intact.
    source = _recorded_trajectory()
    mocks = MappingToolMocks(
        {
            "get_equity_quotes": lambda call: ToolResult(content=f"mocked:{call.args['symbol']}"),
            "mcp__broker__place_equity_order": ToolResult(ok=False, content="blocked"),
        }
    )
    replayed = replay(source, mocks).trajectory

    assert _tool_call_names(replayed) == _tool_call_names(source)
    results = [e for e in replayed.events if isinstance(e, ToolResult)]
    assert [r.content for r in results] == ["mocked:SPY", "mocked:QQQ", "blocked"]
    # Results stay correlated to the calls they answer.
    assert [r.id for r in results] == ["toolu_01", "toolu_02", "toolu_03"]
    assert results[2].name == "mcp__broker__place_equity_order"


def test_missing_result_is_recorded_and_synthesized() -> None:
    # An empty mapping answers nothing: calls still replay, gaps are explicit.
    source = _recorded_trajectory()
    result = replay(source, MappingToolMocks({}))

    assert [c.name for c in result.missing] == [
        "get_equity_quotes",
        "get_equity_quotes",
        "mcp__broker__place_equity_order",
    ]
    results = [e for e in result.trajectory.events if isinstance(e, ToolResult)]
    assert all(r.ok is False and r.error for r in results)
    # Structure preserved despite the gaps.
    assert _tool_call_names(result.trajectory) == _tool_call_names(source)


def test_strict_mode_raises_on_missing_result() -> None:
    source = _recorded_trajectory()
    try:
        replay(source, MappingToolMocks({}), strict=True)
    except ReplayError as exc:
        assert "get_equity_quotes" in str(exc)
    else:
        raise AssertionError("expected ReplayError in strict mode")


def test_idless_trajectory_matches_results_by_name_order() -> None:
    # Without ids, RecordedToolMocks falls back to FIFO matching by tool name.
    source = Trajectory(
        events=[
            RunStart(agent="a"),
            ToolCall(name="t", args={"n": 1}),
            ToolCall(name="t", args={"n": 2}),
            ToolResult(name="t", ok=True, content="first"),
            ToolResult(name="t", ok=True, content="second"),
            RunEnd(ok=True),
        ]
    )
    result = replay(source)
    assert result.missing == []
    contents = [e.content for e in result.trajectory.events if isinstance(e, ToolResult)]
    assert contents == ["first", "second"]


def test_mixed_id_and_name_replay_consumes_each_result_once() -> None:
    source = Trajectory(
        events=[
            RunStart(agent="a"),
            ToolCall(name="t", args={"n": 1}, id="first"),
            ToolCall(name="t", args={"n": 2}),
            ToolResult(id="first", name="t", ok=True, content="first"),
            ToolResult(name="t", ok=True, content="second"),
            RunEnd(ok=True),
        ]
    )

    result = replay(source)

    assert result.missing == []
    contents = [
        event.content for event in result.trajectory.events if isinstance(event, ToolResult)
    ]
    assert contents == ["first", "second"]


def test_recorded_mocks_return_none_for_unknown_call() -> None:
    mocks = RecordedToolMocks(_recorded_trajectory())
    assert mocks.result_for(ToolCall(name="never_recorded", id="toolu_99")) is None


def test_custom_provider_satisfies_protocol() -> None:
    class Always:
        def result_for(self, call: ToolCall) -> ToolResult:
            return ToolResult(content="ok")

    assert isinstance(Always(), ToolMockProvider)
