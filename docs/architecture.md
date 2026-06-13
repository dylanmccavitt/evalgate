# Architecture (design draft)

> This is a design sketch, not a spec of shipped behavior. Formats will change
> as the slices in [PLAN.md](PLAN.md) land.

## The loop

```
            record                replay              assert            report
 agent run ────────▶ trajectory ────────▶ re-run with ───────▶ results ───────▶ gate
 (live tools)        .jsonl               mocked tools         (pass/fail)      (CI)
```

## Trajectory format

A trajectory is newline-delimited JSON — one event per line — so it streams,
diffs, and version-controls cleanly. Events align with OpenTelemetry GenAI
semantic conventions (spans for model turns and tool calls).

```jsonc
// trajectory.jsonl (illustrative)
{"type": "run.start", "agent": "rsi2-swing", "ts": "2026-06-12T19:45:00Z"}
{"type": "model.turn", "role": "assistant", "stop_reason": "tool_use"}
{"type": "tool.call", "name": "get_equity_quotes", "args": {"symbol": "SPY"}}
{"type": "tool.result", "name": "get_equity_quotes", "ok": true}
{"type": "tool.call", "name": "place_equity_order",
 "args": {"symbol": "SPY", "side": "buy", "notional": 420.0, "dry_run": true}}
{"type": "run.end", "ok": true}
```

## Eval spec

An eval pairs a frozen scenario (a recorded trajectory with mocked tool
results) with assertions over the replayed trajectory. See the worked example
at [`examples/trading-agent/evals/risk-limits.example.yaml`](../examples/trading-agent/evals/risk-limits.example.yaml).

Assertion families (draft):

- **Presence** — `must_call`, `never_called`, call counts.
- **Arguments** — numeric bounds (`max`, `min`, `max_pct_of`), set membership
  (`in` / `not_in`), JSON-schema validation.
- **Ordering** — tool A before tool B.
- **Conditional** — `when: {config.dry_run: true}` guards an assertion.
- **Judge** — optional LLM rubric with a score threshold.

## Determinism

Replays never touch live tools or the network. Tool results come from the
recorded trajectory (or a mock provider). The LLM-judge runs in a cached mode
in CI so the same input yields the same verdict.

## Non-goals

No dashboard, no hosted trace storage, no multi-provider tracing platform.
`evalgate` is a CI wedge that complements observability tools (Langfuse,
LangSmith, Phoenix), not a replacement for them.
