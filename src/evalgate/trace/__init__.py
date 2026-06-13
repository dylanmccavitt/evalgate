"""Trajectory model and Claude Code / MCP tool-call stream parser.

Defines the portable ``trajectory.jsonl`` event schema and parsers that turn
Claude Agent SDK / Claude Code / MCP session output into it.
Slice: "Trajectory trace model + parser" (docs/PLAN.md).
"""

from evalgate.trace.model import (
    Event,
    ModelTurn,
    RunEnd,
    RunStart,
    ToolCall,
    ToolResult,
    Trajectory,
)
from evalgate.trace.parser import parse_stream, parse_stream_jsonl

__all__ = [
    # Event types (discriminated union members)
    "RunStart",
    "ModelTurn",
    "ToolCall",
    "ToolResult",
    "RunEnd",
    "Event",
    # Container + JSONL I/O
    "Trajectory",
    # Stream-json parsers
    "parse_stream",
    "parse_stream_jsonl",
]
