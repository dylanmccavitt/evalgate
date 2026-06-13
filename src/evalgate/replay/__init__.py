"""Deterministic replay engine and mock tool layer.

Re-runs an agent against frozen tool results so a run is offline and
reproducible. Slice: "Deterministic replay engine" (docs/PLAN.md).

The :class:`~evalgate.replay.provider.ToolMockProvider` protocol is the
pluggable seam for sourcing tool results; :func:`~evalgate.replay.engine.replay`
walks a recorded trajectory and reconstructs it against a provider, never
touching a live tool or the network.
"""

from evalgate.replay.engine import ReplayError, ReplayResult, replay
from evalgate.replay.provider import (
    MappingToolMocks,
    RecordedToolMocks,
    ToolMock,
    ToolMockProvider,
)

__all__ = [
    # Replay engine
    "replay",
    "ReplayResult",
    "ReplayError",
    # Mock-tool provider interface + built-ins
    "ToolMockProvider",
    "RecordedToolMocks",
    "MappingToolMocks",
    "ToolMock",
]
