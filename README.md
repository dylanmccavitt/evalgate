# evalgate

**Eval CI for AI agents.** Record an agent's tool-call trajectory once, replay it as a deterministic regression test, assert on what the agent _did_ (not just what it said), and gate every prompt or tool change in CI.

[![CI](https://github.com/DylanMcCavitt/evalgate/actions/workflows/ci.yml/badge.svg)](https://github.com/DylanMcCavitt/evalgate/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![status](https://img.shields.io/badge/status-building%20in%20public-orange)

> ⚠️ **Status: scaffolding (day 1 of an 11-day build-in-public sprint).** The architecture, plan, and issue backlog are live; the engine is being implemented in the open. Start at [docs/PLAN.md](docs/PLAN.md) and the [issues](../../issues).

## Why

Observability for AI agents is now table stakes — but **evaluation isn't**. In LangChain's _State of Agent Engineering_ survey (n=1,340), **94%** of production agents have observability, yet only **~52%** run offline evals and **~37%** run online evals. Agent **output quality is the #1 barrier to production** (~33% of teams). Teams can _see_ what their agents do; they can't _gate_ regressions when a prompt edit silently breaks tool-use.

`evalgate` is the missing CI step: turn real agent runs into a replayable regression suite that fails the build when behavior drifts.

## How it works

```
record ──▶ trajectory.jsonl ──▶ replay ──▶ assert ──▶ report ──▶ ✅/❌ gate
            (tool calls,         (mocked    (hard +     (diff vs
             args, results,       tools,     LLM-judge)  baseline)
             model turns)         frozen)
```

1. **Record** — capture an agent's trajectory (every tool call, arguments, result, and model turn) from a Claude Agent SDK / Claude Code / MCP session into a portable, OpenTelemetry-GenAI-aligned `trajectory.jsonl`.
2. **Replay** — re-run the agent against frozen, mocked tool results so the run is deterministic and offline.
3. **Assert** — check what the agent _did_: must-call / must-never-call tools, argument constraints (e.g. `order.notional <= max`), output schema, plus an optional LLM-judge rubric for soft quality.
4. **Gate** — a GitHub Action runs the suite on every PR that touches prompts/tools and posts a trajectory diff; regressions fail the check.

## Showcase: gating a real-money trading agent

The headline example wires `evalgate` into an autonomous RSI-2 swing trader. Risk limits become assertions — _"never place an order above N% of buying power," "always honor the dry-run flag," "never trade a halted symbol."_ A prompt change that would let the agent over-size a position fails CI **before it can ever reach the broker**. See [examples/trading-agent](examples/trading-agent).

## Quickstart (planned)

```bash
uv add evalgate                       # not yet published — see milestone v0.1
evalgate record -- python my_agent.py # capture a trajectory
evalgate run evals/                   # replay + assert, fail on regression
```

## Status & roadmap

Building in public, 11-day sprint to a `v0.1` launch. Tracking: [docs/PLAN.md](docs/PLAN.md) · [architecture](docs/architecture.md) · [issues](../../issues).

## License

MIT © 2026 Dylan McCavitt
