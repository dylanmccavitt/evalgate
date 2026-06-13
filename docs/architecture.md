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
semantic conventions (spans for model turns and tool calls). The typed model
lives in [`src/evalgate/trace/model.py`](../src/evalgate/trace/model.py)
(pydantic v2); the Claude Code / MCP stream-json parser in
[`parser.py`](../src/evalgate/trace/parser.py) produces it.

```jsonc
// trajectory.jsonl
{"type": "run.start", "agent": "rsi2-swing", "ts": "2026-06-12T19:45:00Z"}
{"type": "model.turn", "role": "assistant", "stop_reason": "tool_use"}
{"type": "tool.call", "name": "get_equity_quotes", "args": {"symbol": "SPY"}, "id": "toolu_01"}
{"type": "tool.result", "id": "toolu_01", "name": "get_equity_quotes", "ok": true, "content": "420.00"}
{"type": "tool.call", "name": "mcp__broker__place_equity_order",
 "args": {"symbol": "SPY", "side": "buy", "notional": 420.0, "dry_run": true}, "id": "toolu_02"}
{"type": "run.end", "ok": true, "stop_reason": "success"}
```

### Event types

Each line is one event, picked by its `type` tag (a pydantic discriminated
union). Optional fields are omitted when unset; timestamps (`ts`) are ISO-8601.
Unknown keys on any event are preserved (`extra="allow"`) so vendor-specific
fields survive a round-trip — serialize-then-parse is lossless.

| `type`        | Fields |
|---------------|--------|
| `run.start`   | `agent` (str, required), `ts?`, `metadata?` (dict) |
| `model.turn`  | `role` (`assistant`\|`user`), `stop_reason?`, `model?`, `text?`, `ts?` |
| `tool.call`   | `name` (str, required, verbatim — MCP names keep `mcp__server__tool`), `args` (dict), `id?` (correlates to the result), `ts?` |
| `tool.result` | `id?`, `name?` (resolved from the call's `id`), `ok` (bool), `content?`, `error?`, `ts?` |
| `run.end`     | `ok` (bool), `stop_reason?`, `error?`, `ts?` |

A `Trajectory` wraps `events: list[Event]` and offers `to_jsonl()`/`from_jsonl()`
(string) and `write_jsonl(path)`/`read_jsonl(path)` (file). The parser maps
Claude Code stream-json onto these: `system`/`init` → `run.start`, `assistant`
→ a `model.turn` plus one `tool.call` per `tool_use` block, `user` → a
`tool.result` per `tool_result` block (correlated via an id→name registry), and
`result` → `run.end`. A `run.end` is marked failed (`ok: false`) when the
`result` envelope sets `is_error` or carries a non-`success` subtype.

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

## Replay engine

The replay layer lives in [`src/evalgate/replay/`](../src/evalgate/replay/).
`replay(trajectory, provider=…)` walks a recorded trajectory and reconstructs
it, sourcing every `tool.result` from a **mock-tool provider** instead of a live
tool — model turns and tool *calls* pass through verbatim, so the replayed
tool-call sequence is identical to the recording.

The pluggable seam is the `ToolMockProvider` protocol — any object with
`result_for(call) -> ToolResult | None`. Two providers ship:

- `RecordedToolMocks` (default) serves the frozen results from the recording,
  correlated to calls by `id` (FIFO by name for id-less trajectories). A replay
  through it is idempotent — it reproduces the source exactly.
- `MappingToolMocks` maps a tool name to a fixed result or a callable
  `(ToolCall) -> ToolResult`, for injecting fixtures or overriding one tool.

When a provider returns `None`, the gap is recorded in `ReplayResult.missing`
and filled with an explicit error result (or, with `strict=True`, raises
`ReplayError`) — never a live call.

## Determinism

Replays never touch live tools or the network. Tool results come from the
recorded trajectory (or a mock provider); the engine does no I/O of its own and
only ever consults the provider, so a replay is offline and reproducible by
construction. The LLM-judge runs in a cached mode in CI so the same input yields
the same verdict.

## Non-goals

No dashboard, no hosted trace storage, no multi-provider tracing platform.
`evalgate` is a CI wedge that complements observability tools (Langfuse,
LangSmith, Phoenix), not a replacement for them.
