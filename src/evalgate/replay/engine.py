"""Deterministic replay of a recorded trajectory against mocked tool results.

:func:`replay` walks a recorded :class:`~evalgate.trace.model.Trajectory` and
reconstructs it, sourcing every tool result from a :class:`~evalgate.replay.
provider.ToolMockProvider` instead of a live tool. Model turns and tool *calls*
pass through verbatim — so the replayed tool-call sequence is identical to the
recording — while each ``tool.result`` is re-derived from the provider and
re-correlated to its call by ``id``/``name``.

The engine performs no I/O of its own: it never imports a network client and
only ever consults the provider, so a replay is offline and reproducible by
construction. With the default :class:`~evalgate.replay.provider.
RecordedToolMocks` provider, ``replay`` is idempotent — it reproduces the source
trajectory exactly.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from evalgate.replay.provider import RecordedToolMocks, ToolMockProvider
from evalgate.trace.model import Event, ToolCall, ToolResult, Trajectory


class ReplayError(RuntimeError):
    """Raised in ``strict`` mode when the provider has no result for a call."""


@dataclass(frozen=True)
class ReplayResult:
    """Outcome of a replay.

    ``trajectory`` is the reconstructed run (same call sequence, mocked
    results). ``missing`` lists the calls the provider could not answer; in
    non-strict mode each gap is filled with an explicit error ``tool.result`` so
    the trajectory stays well-formed and the gaps remain assertable downstream.
    """

    trajectory: Trajectory
    missing: list[ToolCall] = field(default_factory=list)


def replay(
    source: Trajectory,
    provider: ToolMockProvider | None = None,
    *,
    strict: bool = False,
) -> ReplayResult:
    """Replay ``source``, sourcing tool results from ``provider``.

    ``provider`` defaults to :class:`~evalgate.replay.provider.RecordedToolMocks`
    built from ``source`` (a self-replay that reproduces the recording). Pass a
    custom provider to inject fixtures or override tool behavior.

    When the provider returns ``None`` for a recorded result, the call is added
    to :attr:`ReplayResult.missing`. With ``strict=True`` a :class:`ReplayError`
    is raised instead; otherwise an error ``tool.result`` is synthesized so the
    replayed trajectory is still complete.
    """
    if provider is None:
        provider = RecordedToolMocks(source)

    # Index calls by id so each recorded result can be re-correlated to the call
    # it answers, then handed to the provider.
    calls_by_id: dict[str, ToolCall] = {
        event.id: event
        for event in source.events
        if isinstance(event, ToolCall) and event.id is not None
    }

    events: list[Event] = []
    missing: list[ToolCall] = []

    for event in source.events:
        if not isinstance(event, ToolResult):
            # Model turns, tool calls, run markers replay verbatim — the call
            # sequence is the recording's, untouched.
            events.append(event)
            continue

        # Reconstruct the call this result answers (fall back to a minimal one
        # for orphan results so the provider can still match by id/name).
        call = calls_by_id.get(event.id) if event.id is not None else None
        if call is None:
            call = ToolCall(name=event.name or "", id=event.id)

        mocked = provider.result_for(call)
        if mocked is None:
            missing.append(call)
            if strict:
                raise ReplayError(f"no mock result for tool {call.name!r} (id={call.id!r})")
            mocked = ToolResult(
                id=call.id,
                name=call.name,
                ok=False,
                error=f"no mock result for tool {call.name!r}",
            )

        # A result answers *this* call: pin its id/name to the call so
        # correlation holds even when a provider returns a name-keyed template.
        events.append(mocked.model_copy(update={"id": call.id, "name": call.name}))

    return ReplayResult(trajectory=Trajectory(events=events), missing=missing)
