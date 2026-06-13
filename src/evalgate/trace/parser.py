"""Parse Claude Code / Claude Agent SDK / MCP stream-json into a Trajectory.

The Claude Code CLI (``--output-format stream-json``) and the Agent SDK emit a
stream of JSON envelopes. This module maps those envelopes onto the portable
event model in :mod:`evalgate.trace.model`:

================================  ==========================================
stream-json envelope              trajectory event(s)
================================  ==========================================
``system`` / ``subtype: init``    one ``run.start``
``assistant``                     one ``model.turn`` + a ``tool.call`` per
                                  ``tool_use`` content block
``user``                          a ``tool.result`` per ``tool_result`` block
``result``                        one ``run.end``
================================  ==========================================

The parser is deliberately tolerant: optional fields default, and unknown
envelope types are skipped rather than raising. Tool results are correlated
back to their tool name via an id→name registry built from the ``tool_use``
blocks seen earlier in the stream. MCP tool names (``mcp__server__tool``) are
preserved verbatim.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from typing import Any

from evalgate.trace.model import (
    Event,
    ModelTurn,
    RunEnd,
    RunStart,
    ToolCall,
    ToolResult,
    Trajectory,
)


def parse_stream(messages: Iterable[dict[str, Any]]) -> Trajectory:
    """Convert an iterable of stream-json envelopes into a ``Trajectory``."""
    events: list[Event] = []
    # Maps tool_use id → tool name so ``user`` tool_result blocks can be
    # correlated back to the tool that produced them.
    tool_names: dict[str, str] = {}

    for message in messages:
        msg_type = message.get("type")
        if msg_type == "system":
            event = _parse_system(message)
            if event is not None:
                events.append(event)
        elif msg_type == "assistant":
            events.extend(_parse_assistant(message, tool_names))
        elif msg_type == "user":
            events.extend(_parse_user(message, tool_names))
        elif msg_type == "result":
            events.append(_parse_result(message))
        # Unknown envelope types are skipped — be forgiving about the stream.

    return Trajectory(events=events)


def parse_stream_jsonl(text: str) -> Trajectory:
    """Convert a JSONL string of stream-json envelopes into a ``Trajectory``."""
    messages = [json.loads(line) for line in text.splitlines() if line.strip()]
    return parse_stream(messages)


def _parse_system(message: dict[str, Any]) -> RunStart | None:
    """Map a ``system``/``init`` envelope to ``run.start`` (else skip)."""
    if message.get("subtype") != "init":
        return None
    # Anything beyond the agent name (cwd, tools, mcp_servers, session_id, ...)
    # is preserved as metadata so the init context survives a round-trip.
    metadata = {key: value for key, value in message.items() if key not in ("type", "subtype")}
    agent = metadata.pop("agent", None) or message.get("model") or "agent"
    return RunStart(agent=str(agent), metadata=metadata or None)


def _parse_assistant(message: dict[str, Any], tool_names: dict[str, str]) -> list[Event]:
    """Map an ``assistant`` envelope to a ``model.turn`` plus ``tool.call``s."""
    inner = message.get("message", {})
    content = inner.get("content", [])

    text = _join_text(content)
    events: list[Event] = [
        ModelTurn(
            role=inner.get("role", "assistant"),
            stop_reason=inner.get("stop_reason"),
            model=inner.get("model"),
            text=text or None,
        )
    ]

    for block in _blocks(content):
        if block.get("type") != "tool_use":
            continue
        call_id = block.get("id")
        name = block.get("name", "")
        if call_id is not None:
            tool_names[call_id] = name  # remember for the matching result
        events.append(
            ToolCall(
                name=name,
                args=block.get("input") or {},
                id=call_id,
            )
        )

    return events


def _parse_user(message: dict[str, Any], tool_names: dict[str, str]) -> list[ToolResult]:
    """Map a ``user`` envelope's ``tool_result`` blocks to ``tool.result``s."""
    inner = message.get("message", {})
    events: list[ToolResult] = []

    for block in _blocks(inner.get("content", [])):
        if block.get("type") != "tool_result":
            continue
        use_id = block.get("tool_use_id")
        is_error = bool(block.get("is_error", False))
        content = block.get("content")
        # On error, surface a readable message: the joined text of the content
        # blocks (or the bare string), never a Python repr. ``content`` stays
        # structured as-is.
        error = (_join_text(content) or None) if is_error else None
        events.append(
            ToolResult(
                id=use_id,
                name=tool_names.get(use_id) if use_id is not None else None,
                ok=not is_error,
                content=content,
                error=error,
            )
        )

    return events


def _parse_result(message: dict[str, Any]) -> RunEnd:
    """Map a ``result`` envelope to ``run.end``."""
    subtype = message.get("subtype")
    # The run failed if it explicitly says so, or carries an error subtype.
    is_error = bool(message.get("is_error", False)) or (
        subtype is not None and subtype != "success"
    )
    return RunEnd(
        ok=not is_error,
        stop_reason=subtype,
        error=message.get("result") if is_error else None,
    )


def _blocks(content: Any) -> list[dict[str, Any]]:
    """Return ``content`` as a list of block dicts (string content → [])."""
    if isinstance(content, list):
        return [block for block in content if isinstance(block, dict)]
    return []


def _join_text(content: Any) -> str:
    """Concatenate the ``text`` blocks of assistant content.

    Claude Code sends content as a list of blocks; older/simpler shapes may
    send a bare string. Both are handled.
    """
    if isinstance(content, str):
        return content
    parts = [
        block["text"]
        for block in _blocks(content)
        if block.get("type") == "text" and isinstance(block.get("text"), str)
    ]
    return "".join(parts)
