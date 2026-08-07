# westeros-sim

*The Heir of Dragonstone* — an AI-driven, persistent political simulation
set in an alternate-history branch of *Fire & Blood* (Dance of the
Dragons), diverging at the Battle of the Gullet, 130 AC. The player
commands the surviving heir, Jacaerys Velaryon, through Claude; a
deterministic Python engine — not the model — decides what happens.

Full design rationale, data model, and the phased implementation plan live
in [`docs/architecture.md`](docs/architecture.md). Architectural rules
that must never be violated are in [`CLAUDE.md`](CLAUDE.md).

## Status

This repository currently implements **Implementation Spec 001 — Project
Skeleton**: package layout, tooling, and the core interfaces (`Command`,
`CommandHandler`, `Query`, `WorldTransaction`, `Event`, `WorldClock`). No
gameplay yet — see `docs/architecture.md` §95 for the spec sequence that
builds on top of this.

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
uv run westeros version
```
