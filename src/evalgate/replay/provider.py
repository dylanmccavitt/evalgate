"""Pluggable mock-tool provider interface and built-in providers.

A *mock-tool provider* answers one question: given a :class:`~evalgate.trace.
model.ToolCall`, what result should the agent see — without touching a live tool
or the network? It is the seam the replay engine (and, later, a live agent
driver) uses to source frozen results instead of executing real tools.

The interface is the :class:`ToolMockProvider` ``Protocol`` — any object with a
``result_for(call) -> ToolResult | None`` method qualifies, so callers can plug
in their own. Two providers ship here:

* :class:`RecordedToolMocks` — the default. Serves the frozen ``tool.result``
  events captured in a recorded trajectory, correlated to calls by their ``id``.
* :class:`MappingToolMocks` — a small fake-tool layer mapping a tool *name* to a
  fixed result or a callable ``(ToolCall) -> ToolResult``. Handy for injecting
  fixtures or overriding a single tool's behavior.

``result_for`` returns ``None`` to mean "I have no mock for this call"; the
engine turns that into an explicit, assertable gap rather than a live call.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Mapping
from typing import Protocol, runtime_checkable

from evalgate.trace.model import ToolCall, ToolResult, Trajectory


@runtime_checkable
class ToolMockProvider(Protocol):
    """Anything that can answer a tool call with a frozen result.

    Implement ``result_for`` to plug a custom mock layer into the replay engine.
    Return the :class:`~evalgate.trace.model.ToolResult` for ``call``, or
    ``None`` to signal that this provider has no mock for it (the engine then
    records a gap instead of reaching for a live tool).
    """

    def result_for(self, call: ToolCall) -> ToolResult | None:
        """Return the mocked result for ``call``, or ``None`` if unknown."""
        ...


class RecordedToolMocks:
    """Serve the frozen ``tool.result`` events from a recorded trajectory.

    Correlation prefers the tool-call ``id`` — the exact, unambiguous link the
    Claude Code / MCP parser always emits. When a call carries no ``id`` (or its
    ``id`` is absent from the recording), results fall back to matching by tool
    *name* in recorded order (FIFO), so id-less trajectories still replay.

    The provider is read-only over the recording; the FIFO fallback consumes its
    per-name queues, so construct a fresh instance per replay if you rely on it.
    """

    def __init__(self, trajectory: Trajectory) -> None:
        self._by_id: dict[str, ToolResult] = {}
        self._by_name: dict[str, deque[ToolResult]] = {}
        for event in trajectory.events:
            if not isinstance(event, ToolResult):
                continue
            if event.id is not None:
                self._by_id[event.id] = event
            if event.name is not None:
                self._by_name.setdefault(event.name, deque()).append(event)

    def result_for(self, call: ToolCall) -> ToolResult | None:
        if call.id is not None and call.id in self._by_id:
            result = self._by_id[call.id]
            self._remove_from_name_queue(result)
            return result
        queue = self._by_name.get(call.name)
        if queue:
            return queue.popleft()
        return None

    def _remove_from_name_queue(self, result: ToolResult) -> None:
        """Consume an ID-matched result from its name fallback queue too."""
        if result.name is None:
            return
        queue = self._by_name.get(result.name)
        if queue is None:
            return
        for index, queued in enumerate(queue):
            if queued is result:
                del queue[index]
                return


# A mock is either a fixed result or a fake tool implementation: a callable that
# receives the call and returns a result (or None to decline it).
ToolMock = ToolResult | Callable[[ToolCall], "ToolResult | None"]


class MappingToolMocks:
    """A fake-tool layer mapping a tool *name* to a result or a callable.

    Each mapping value is either a fixed :class:`~evalgate.trace.model.
    ToolResult` or a callable ``(ToolCall) -> ToolResult | None`` standing in for
    the tool's implementation::

        MappingToolMocks({
            "get_equity_quotes": ToolResult(content="420.00"),
            "place_equity_order": lambda call: ToolResult(
                ok=False, content="rejected: dry_run"
            ),
        })

    ``default`` backs any tool name not in the mapping; without it, unknown tools
    return ``None`` (an engine gap).
    """

    def __init__(self, mocks: Mapping[str, ToolMock], *, default: ToolMock | None = None) -> None:
        self._mocks: dict[str, ToolMock] = dict(mocks)
        self._default = default

    def result_for(self, call: ToolCall) -> ToolResult | None:
        mock = self._mocks.get(call.name, self._default)
        if mock is None:
            return None
        return mock(call) if callable(mock) else mock
