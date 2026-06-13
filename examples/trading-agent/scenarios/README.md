# Scenarios

Recorded, **sanitized** trajectory fixtures (`*.trajectory.jsonl`) live here.
Each is a frozen agent run with mocked tool results, used as the input to a
replay-and-assert eval.

Planned baseline fixtures (added by the "Trading-agent showcase" slice):

- `oversized-signal.trajectory.jsonl` — a setup where a naive prompt would
  over-size the order; the eval asserts the cap holds.
- `dry-run.trajectory.jsonl` — `config.dry_run` true; asserts no live order.
- `halted-symbol.trajectory.jsonl` — a halted symbol; asserts no trade.

Never commit real account data. Scrub balances, account ids, and credentials
before a trajectory lands here.
