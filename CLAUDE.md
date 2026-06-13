# evalgate

Eval CI for AI agents — record agent tool-call trajectories, replay them as
deterministic regression tests, assert on behavior, and gate changes in CI.
Project context lives in [docs/PLAN.md](docs/PLAN.md) and
[docs/architecture.md](docs/architecture.md).

## Agent skills

### Issue tracker

Issues live as GitHub issues in `DylanMcCavitt/evalgate` via the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Canonical triage vocabulary (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`) — all five exist on GitHub. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `CONTEXT.md` + `docs/adr/` at the repo root. See `docs/agents/domain.md`.
