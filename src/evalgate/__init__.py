"""evalgate — eval CI for AI agents.

Record agent trajectories, replay them as deterministic regression tests,
assert on tool-use behavior, and gate changes in CI.

The implementation lands slice-by-slice; see ``docs/PLAN.md``.
"""

__version__ = "0.1.0.dev0"
