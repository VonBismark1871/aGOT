# westeros-sim

An AI-driven persistent political simulation set in an alternate-history
branch of *Fire & Blood* (Dance of the Dragons). Full design context lives
in [`docs/architecture.md`](docs/architecture.md) — read it before making
structural changes; this file only states the non-negotiable rules.

## What this project is

A deterministic game engine (Python, SQLite) that Claude drives through a
narrow set of MCP tools. Claude interprets player intent and narrates
outcomes; it never simulates the world itself. See
`docs/architecture.md` §1–§3 for the full framing.

## Non-negotiable architecture rules

These rules exist so that a misbehaving or fully compromised game-master
agent is *incapable* of corrupting world state — not merely instructed not
to (see §97). Every rule below must be enforced by module boundaries and
tests, not by prompting.

1. **Never put game rules inside MCP handlers.** MCP tool handlers only
   translate a call into an `application/commands` or `application/queries`
   invocation. All rules live in `domain/`.
2. **Never mutate persistent state outside an application `Command`.**
   There is no code path from an MCP tool, a script, or a query to raw
   writes on `campaign.sqlite`.
3. **Never expose generic database mutation tools to the game-master
   agent.** No `set_world_state`, no SQL access, no `change_relationship`,
   `kill_character`, `set_location`, etc. as AI-facing tools — those are
   internal domain functions only (§41).
4. **Never use LLM output as authoritative state.** Narration is flavour;
   the `ActionResult` returned by a command is the only source of truth
   the narration may draw on (§44–§45).
5. **Every state-changing command must produce an event**, recorded in the
   same transaction as the state change (§6, §20).
6. **Every state-changing command must be transactional.** A failed
   command leaves the database byte-for-byte unchanged (§43).
7. **Every consequential random result must use `SimulationRNG`.** Claude
   never invents or receives a raw roll (§8).
8. **Player-facing queries must respect player knowledge.** Query tools
   are named `query_known_*`; there is no `query_world_truth` reachable by
   the game-master agent (§14, §39, §52).
9. **Future canon after the scenario's divergence point is not
   authoritative.** Nothing in the scheduler encodes "what happened in the
   book" past the divergence — only the causes (goals, positions, forces)
   that could lead there or somewhere else (§4).

## Layering

```
domain/        no dependency on application, mcp, or Claude
application/    commands + queries + services; depends on domain only
simulation/     scheduler, RNG, NPC AI; depends on domain + application
persistence/    SQLAlchemy models/repositories; implements domain interfaces
mcp/            thin adapter: MCP tool -> application command/query
cli/            thin adapter: CLI command -> application command/query
```

`domain/` must never import from `mcp/`, `simulation/`, `persistence/`, or
any Claude/Agent SDK package. Tests enforce this (see
`tests/unit/test_layering.py` once it exists).

## Working on this repo

- This is Implementation Spec 001 (project skeleton) territory: interfaces
  and structure, not gameplay. Follow the spec sequence in
  `docs/architecture.md` §95 — don't jump ahead to a later spec's
  responsibilities inside an earlier one.
- Type hints everywhere; every new module needs tests.
- Prefer small, composable domain services over god-objects; see §62 for
  why domain logic must live next to the system it governs
  (`domain/diplomacy/`, `domain/military/`, ...) rather than being
  reimplemented inside `mcp/`.
