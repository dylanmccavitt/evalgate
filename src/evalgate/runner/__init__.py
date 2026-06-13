"""Scenario loader and eval runner.

Discovers scenarios + specs, runs replay → assert → judge for each, and
aggregates pass/fail with CI-friendly exit codes.
Slice: "Scenario loader + eval runner" (docs/PLAN.md).
"""
