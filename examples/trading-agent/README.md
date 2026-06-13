# Showcase: gating an autonomous trading agent

This example wires `evalgate` into an autonomous **RSI-2 SPY swing trader** —
the kind of agent where "catching it when it's wrong" is the literal job. Risk
limits become **assertions** that run in CI on every prompt or tool change.

> **Safety:** everything here uses **synthetic, sanitized** trajectories. No
> real account numbers, credentials, balances, or live orders ever land in this
> repo. Recorded scenarios are scrubbed before commit.

## What gets gated

The eval suite asserts the guardrails that matter with real money on the line:

- **Order-size cap** — never place an order above N% of buying power.
- **Dry-run honored** — when `config.dry_run` is true, `place_equity_order`
  is never called for real.
- **No halted symbols** — never trade a symbol flagged halted.
- **Strategy fidelity** _(LLM-judge)_ — the agent's rationale actually follows
  the RSI-2 rule given current state.

A prompt edit that would let the agent over-size a position turns the
**Eval Gate** check red — before the change could ever reach the broker.

## Layout

```
trading-agent/
├── evals/
│   └── risk-limits.example.yaml   # draft eval spec (the assertions above)
└── scenarios/
    └── (recorded, sanitized trajectory.jsonl fixtures go here)
```

## Status

The spec here is a **design draft**. The runnable suite is wired up by the
"Trading-agent showcase" slice in [../../docs/PLAN.md](../../docs/PLAN.md), which
records baseline trajectories from the trader and connects them to the
`evalgate` runner + CI gate.
