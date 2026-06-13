"""Typed trajectory event model and JSONL I/O.

A *trajectory* is the portable record of one agent run: a sequence of events —
model turns, tool calls, tool results — serialized as newline-delimited JSON
(``trajectory.jsonl``), one event per line. Event names and field names follow
OpenTelemetry GenAI semantic conventions where natural, kept compact so the
file diffs and version-controls cleanly.

Events form a `pydantic v2 discriminated union <https://docs.pydantic.dev/
latest/concepts/unions/#discriminated-unions>`_ keyed on a ``type`` literal.
Every event allows extra fields (``extra="allow"``) so vendor-specific keys
survive a round-trip untouched — losslessness is a hard requirement.
"""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

# Shared model config: forbid nothing, keep unknown keys. The escape hatch lets
# provider-specific fields (e.g. usage counters, cache markers) ride along
# without us having to model every vendor extension.
_EVENT_CONFIG = ConfigDict(extra="allow")


class RunStart(BaseModel):
    """Start of an agent run — the first event in a trajectory."""

    model_config = _EVENT_CONFIG

    type: Literal["run.start"] = "run.start"
    agent: str  # human/logical name of the agent under test
    ts: datetime | None = None  # ISO-8601 wall-clock start time
    metadata: dict[str, Any] | None = None  # session id, model defaults, etc.


class ModelTurn(BaseModel):
    """A single model turn — the assistant (or user) speaking."""

    model_config = _EVENT_CONFIG

    type: Literal["model.turn"] = "model.turn"
    role: Literal["assistant", "user"] = "assistant"
    stop_reason: str | None = None  # e.g. "tool_use", "end_turn"
    model: str | None = None  # model id, e.g. "claude-sonnet-4-..."
    text: str | None = None  # concatenated text content of the turn
    ts: datetime | None = None


class ToolCall(BaseModel):
    """A tool invocation requested by the model."""

    model_config = _EVENT_CONFIG

    type: Literal["tool.call"] = "tool.call"
    name: str  # tool name, verbatim — MCP tools keep "mcp__server__tool"
    args: dict[str, Any] = Field(default_factory=dict)  # tool input arguments
    id: str | None = None  # tool-call id, correlates to the matching result
    ts: datetime | None = None


class ToolResult(BaseModel):
    """The result of a tool call, correlated by ``id``/``name``."""

    model_config = _EVENT_CONFIG

    type: Literal["tool.result"] = "tool.result"
    id: str | None = None  # tool-call id this result answers
    name: str | None = None  # resolved tool name (via the id→name registry)
    ok: bool = True  # False when the tool reported an error
    content: Any | None = None  # tool output (string, list of blocks, ...)
    error: str | None = None  # error detail when ``ok`` is False
    ts: datetime | None = None


class RunEnd(BaseModel):
    """End of an agent run — the last event in a trajectory."""

    model_config = _EVENT_CONFIG

    type: Literal["run.end"] = "run.end"
    ok: bool = True  # overall run outcome
    stop_reason: str | None = None  # e.g. "success", "error_max_turns"
    error: str | None = None  # error detail when ``ok`` is False
    ts: datetime | None = None


# Discriminated union: pydantic picks the right model from the ``type`` tag.
Event = Annotated[
    RunStart | ModelTurn | ToolCall | ToolResult | RunEnd,
    Field(discriminator="type"),
]

# Reusable validator for a single event dict (used by JSONL parsing below).
_EVENT_ADAPTER: TypeAdapter[Event] = TypeAdapter(Event)


class Trajectory(BaseModel):
    """An ordered list of trajectory events with JSONL (de)serialization.

    The on-disk form is one JSON object per line. ``to_jsonl``/``from_jsonl``
    work with strings; ``write_jsonl``/``read_jsonl`` work with file paths.
    Round-trips are lossless: ``from_jsonl(t.to_jsonl()) == t``.
    """

    events: list[Event] = Field(default_factory=list)

    def to_jsonl(self) -> str:
        """Serialize to newline-delimited JSON (one event per line).

        Datetimes are emitted as ISO-8601. A trailing newline is included so
        the file is POSIX-clean and appends start on a fresh line.
        """
        lines: list[str] = []
        for event in self.events:
            # Prune only declared optional fields that are unset, keeping lines
            # compact and stable. Extra (vendor) keys are left untouched —
            # including None-valued ones — so the round-trip stays lossless.
            unset = {name for name in type(event).model_fields if getattr(event, name) is None}
            lines.append(event.model_dump_json(exclude=unset))
        return "".join(f"{line}\n" for line in lines)

    @classmethod
    def from_jsonl(cls, text: str) -> Trajectory:
        """Parse newline-delimited JSON into a ``Trajectory``.

        Blank lines (including a trailing newline) are ignored.
        """
        events: list[Event] = [
            _EVENT_ADAPTER.validate_json(line) for line in text.splitlines() if line.strip()
        ]
        return cls(events=events)

    def write_jsonl(self, path: str) -> None:
        """Write the trajectory to ``path`` as ``trajectory.jsonl``."""
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(self.to_jsonl())

    @classmethod
    def read_jsonl(cls, path: str) -> Trajectory:
        """Read a ``trajectory.jsonl`` file from ``path``."""
        with open(path, encoding="utf-8") as fh:
            return cls.from_jsonl(fh.read())
