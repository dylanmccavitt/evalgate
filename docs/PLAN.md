# evalgate — build plan

An 11-day, build-in-public sprint to a `v0.1` that demonstrates a working
**record → replay → assert → gate** loop, with an autonomous trading agent
wired into CI as the showcase.

## North star

A hiring manager (or user) can open the repo and see, in one PR, an agent
behavior regression caught by CI: a prompt change that would let a trading
agent over-size an order turns the eval check red **before** the order could
reach a broker.

## Principles

- **Narrow wedge, not a platform.** No dashboard, hosted storage, or
  multi-provider tracing. The incumbents own platforms; `evalgate` owns the CI
  step.
- **Assert on behavior, not prose.** Evals check the tool-call trajectory
  (what the agent _did_), with an optional LLM-judge for soft quality.
- **Deterministic by default.** Replays use frozen, mocked tool results so
  runs are offline and reproducible.
- **Ship the signals.** Tests, evals, CI, a real deployment, and a
  failure-mode write-up — the artifacts that actually read as production work.

## Slices

Each slice below is one GitHub issue → one branch → one PR.

### 1. Trajectory trace model + Claude Code / MCP stream parser
Define the portable `trajectory.jsonl` event schema (model turns, tool calls,
arguments, results, timing) aligned with OpenTelemetry GenAI semantic
conventions. Parse Claude Agent SDK / Claude Code / MCP session output into it.
**Done when:** a recorded session round-trips to/from the schema with a typed
(pydantic) model and a documented spec.
_Labels:_ `area:core`, `type:feature`

### 2. Deterministic replay engine + mock tool layer
Re-run an agent against frozen tool results captured in a trajectory, so the
run is offline and reproducible. Pluggable tool-mock interface.
**Done when:** replaying a recorded trajectory reproduces the same tool-call
sequence without live tool/network access.
_Labels:_ `area:core`, `type:feature` · _depends on:_ #1

### 3. Eval spec format + assertion engine
A declarative spec (`*.eval.yaml`) plus an engine that evaluates assertions
over a replayed trajectory: `must_call` / `never_called`, argument
constraints (numeric bounds, set membership, schema), ordering, and
conditionals (`when`).
**Done when:** the example `risk-limits` spec passes against a good trajectory
and fails against a bad one, with a structured result.
_Labels:_ `area:core`, `type:feature` · _depends on:_ #1

### 4. LLM-judge rubric scoring (optional soft quality)
Score a trajectory against a natural-language rubric via the Claude API, with a
threshold and a cached, deterministic-in-CI mode.
**Done when:** a rubric returns a calibrated score and gates on a threshold.
_Labels:_ `area:core`, `type:feature` · _depends on:_ #3

### 5. Scenario loader + eval runner
Discover scenarios + specs in a directory, run replay → assert → judge for
each, and aggregate pass/fail with exit codes suitable for CI.
**Done when:** `evalgate run <dir>` returns non-zero on any failed eval.
_Labels:_ `area:core`, `type:feature` · _depends on:_ #2, #3

### 6. CLI + report renderer
`evalgate record | run | replay | report`. Human-readable Rich output locally;
a Markdown trajectory-diff report for PR comments.
**Done when:** the CLI runs the example suite and emits both console and
Markdown reports.
_Labels:_ `area:cli`, `type:feature` · _depends on:_ #5

### 7. GitHub Action: eval gate
A reusable workflow / composite action that runs the suite on PRs and posts the
trajectory diff as a sticky comment; red on regression. Replaces the dormant
placeholder in `.github/workflows/evals.yml`.
**Done when:** a demo PR shows the gate failing on a behavior regression.
_Labels:_ `area:ci`, `type:feature` · _depends on:_ #6

### 8. Trading-agent showcase
Wire `evalgate` into the RSI-2 swing trader: risk-limit assertions
(order-size cap, dry-run honored, no halted symbols), baseline trajectories,
and scenarios — all with **synthetic/sanitized** data, never real account
state.
**Done when:** the example suite gates a prompt change in CI end-to-end.
_Labels:_ `area:example`, `type:feature` · _depends on:_ #7

### 9. Tests + coverage + enable test CI
Unit tests across trace/replay/assertions/runner; enable the commented-out
`pytest` job in `ci.yml`.
**Done when:** `uv run pytest --cov` is green in CI with meaningful coverage.
_Labels:_ `area:core`, `type:test` · _depends on:_ #5

### 10. Docs, failure-mode write-up + packaging
README quickstart that actually runs, an architecture doc, a written
failure-mode analysis of the trading agent (where it breaks, how evalgate
catches it), and PyPI packaging/release for `v0.1`. **Check PyPI name
availability** before release; fallbacks: `evalgate-ci`, `agent-evalgate`.
**Done when:** `uv add evalgate` installs a working CLI and the write-up is
published.
_Labels:_ `area:docs`, `type:chore` · _depends on:_ #8, #9

## Rough day map

| Days | Focus |
|------|-------|
| 1    | Scaffold, repo, issues (this) |
| 2–3  | #1 trace model + parser |
| 3–4  | #2 replay + mock tools |
| 4–5  | #3 assertion engine (+ #4 judge if time) |
| 6    | #5 runner |
| 7    | #6 CLI + report |
| 8    | #7 Action gate |
| 9    | #8 trading showcase |
| 10   | #9 tests + CI green |
| 11   | #10 docs + write-up + publish + launch |
