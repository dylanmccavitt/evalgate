# Contributing

`evalgate` is being built in public over a short sprint. Issues labeled
`good first issue` are the easiest places to start.

## Dev setup

```bash
uv sync --extra dev      # create the venv and install dev deps
uv run pytest            # run the test suite
uv run ruff check        # lint
uv run ruff format       # format
```

## Conventions

- One issue → one branch → one PR. Branch names follow `feat/…`, `fix/…`, `docs/…`.
- Keep PRs scoped to a single slice from [docs/PLAN.md](docs/PLAN.md).
- New behavior ships with a test and, where it touches agent behavior, an eval.

## Scope

The goal of `v0.1` is a working **record → replay → assert → gate** loop with the
trading-agent example wired into CI. Platform-scale features (dashboards, hosted
storage, multi-provider tracing) are explicitly out of scope — `evalgate` is a
narrow CI wedge, not an observability platform.
