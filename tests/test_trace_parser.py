"""Tests for the Claude Code / MCP stream-json parser."""

from __future__ import annotations

import json

from evalgate.trace import (
    ModelTurn,
    RunEnd,
    RunStart,
    ToolCall,
    ToolResult,
    parse_stream,
    parse_stream_jsonl,
)

# A small but realistic Claude Code stream-json session: an init line, an
# assistant turn that calls an MCP tool, the matching user tool_result, and a
# final success result.
_STREAM = [
    {
        "type": "system",
        "subtype": "init",
        "session_id": "sess-1",
        "model": "claude-sonnet-4",
        "tools": ["Bash", "mcp__broker__get_equity_quotes"],
        "cwd": "/repo",
    },
    {
        "type": "assistant",
        "message": {
            "role": "assistant",
            "model": "claude-sonnet-4",
            "stop_reason": "tool_use",
            "content": [
                {"type": "text", "text": "Let me fetch the quote."},
                {
                    "type": "tool_use",
                    "id": "toolu_01",
                    "name": "mcp__broker__get_equity_quotes",
                    "input": {"symbol": "SPY"},
                },
            ],
        },
    },
    {
        "type": "user",
        "message": {
            "role": "user",
            "content": [
                {
                    "type": "tool_result",
                    "tool_use_id": "toolu_01",
                    "content": "420.00",
                    "is_error": False,
                }
            ],
        },
    },
    {"type": "result", "subtype": "success", "is_error": False, "result": "done"},
]


def test_parse_produces_expected_event_sequence() -> None:
    traj = parse_stream(_STREAM)
    types = [event.type for event in traj.events]
    assert types == [
        "run.start",
        "model.turn",
        "tool.call",
        "tool.result",
        "run.end",
    ]


def test_run_start_captures_agent_and_metadata() -> None:
    traj = parse_stream(_STREAM)
    start = traj.events[0]
    assert isinstance(start, RunStart)
    # No explicit agent in the init envelope → falls back to the model id.
    assert start.agent == "claude-sonnet-4"
    assert start.metadata is not None
    assert start.metadata["session_id"] == "sess-1"


def test_model_turn_extracts_text_and_stop_reason() -> None:
    turn = parse_stream(_STREAM).events[1]
    assert isinstance(turn, ModelTurn)
    assert turn.role == "assistant"
    assert turn.stop_reason == "tool_use"
    assert turn.text == "Let me fetch the quote."


def test_tool_call_preserves_mcp_name_and_args() -> None:
    call = parse_stream(_STREAM).events[2]
    assert isinstance(call, ToolCall)
    # MCP names must be kept verbatim, not stripped of the mcp__ prefix.
    assert call.name == "mcp__broker__get_equity_quotes"
    assert call.args == {"symbol": "SPY"}
    assert call.id == "toolu_01"


def test_tool_result_is_correlated_to_tool_name() -> None:
    result = parse_stream(_STREAM).events[3]
    assert isinstance(result, ToolResult)
    assert result.id == "toolu_01"
    # Name resolved via the id→name registry built from the tool_use block.
    assert result.name == "mcp__broker__get_equity_quotes"
    assert result.ok is True
    assert result.content == "420.00"


def test_run_end_reflects_success_subtype() -> None:
    end = parse_stream(_STREAM).events[4]
    assert isinstance(end, RunEnd)
    assert end.ok is True
    assert end.stop_reason == "success"


def test_jsonl_entrypoint_matches_iterable_entrypoint() -> None:
    text = "\n".join(json.dumps(message) for message in _STREAM)
    assert parse_stream_jsonl(text) == parse_stream(_STREAM)


def test_error_tool_result_sets_ok_false() -> None:
    stream = [
        {
            "type": "assistant",
            "message": {
                "role": "assistant",
                "content": [
                    {"type": "tool_use", "id": "t1", "name": "Bash", "input": {"cmd": "x"}}
                ],
            },
        },
        {
            "type": "user",
            "message": {
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "t1",
                        "content": "command not found",
                        "is_error": True,
                    }
                ]
            },
        },
    ]
    result = parse_stream(stream).events[-1]
    assert isinstance(result, ToolResult)
    assert result.ok is False
    assert result.name == "Bash"
    assert result.error == "command not found"


def test_error_field_joins_block_content_not_repr() -> None:
    # The usual list-of-blocks content shape: ``error`` should be the joined
    # text, never a Python repr like "[{'type': 'text', ...}]".
    stream = [
        {
            "type": "user",
            "message": {
                "content": [
                    {
                        "type": "tool_result",
                        "tool_use_id": "t9",
                        "content": [{"type": "text", "text": "oops"}],
                        "is_error": True,
                    }
                ]
            },
        }
    ]
    result = parse_stream(stream).events[-1]
    assert isinstance(result, ToolResult)
    assert result.error == "oops"
    # Structured content is retained as-is.
    assert result.content == [{"type": "text", "text": "oops"}]


def test_error_result_subtype_marks_run_failed() -> None:
    end = parse_stream([{"type": "result", "subtype": "error_max_turns"}]).events[0]
    assert isinstance(end, RunEnd)
    assert end.ok is False
    assert end.stop_reason == "error_max_turns"


def test_unknown_envelope_types_are_skipped() -> None:
    stream = [
        {"type": "stream_event", "event": {"type": "content_block_delta"}},
        {"type": "result", "subtype": "success"},
    ]
    traj = parse_stream(stream)
    # The unknown ``stream_event`` is dropped; only the result survives.
    assert [event.type for event in traj.events] == ["run.end"]


def test_missing_optional_fields_do_not_crash() -> None:
    stream = [
        {"type": "system", "subtype": "init"},
        {"type": "assistant", "message": {"content": []}},
        {"type": "user", "message": {"content": []}},
        {"type": "result"},
    ]
    traj = parse_stream(stream)
    assert [event.type for event in traj.events] == [
        "run.start",
        "model.turn",
        "run.end",
    ]
