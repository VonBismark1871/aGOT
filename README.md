# The Heir of Dragonstone

An AI-narrated interactive story set in an alternate-history branch of
*Fire & Blood* (Dance of the Dragons): the Battle of the Gullet goes the
other way, Rhaenyra dies, and her son Jacaerys survives to inherit her
claim and her war. What happens from there isn't scripted from the book
— it's played out.

## How this works

There's no game to install and no engine to run. Open a Claude Code chat
in this repository and just talk — describe what Jacaerys does or says,
and Claude narrates the story directly, in character as game master, no
special command needed.

```
Джейсерис осматривает Драконий Камень после битвы.
```

Claude reads `story/state.md` for exactly where things stand (dates,
locations, relationships, threads already in motion) and the relevant
file under `story/lore/` for background, then narrates what happens —
and updates `story/state.md` afterward so the story keeps its memory
across turns, and across brand new chats.

## Files

- `CLAUDE.md` — the narrator's brief: how to read state, how to
  narrate, how to write state back. Short by design.
- `story/state.md` — the living memory of the story right now. Read
  this first if you want to know where things stand.
- `story/lore/` — the setting, covering the whole of Westeros:
  `world.md` (premise, tone, scope), `houses.md` (every great house and
  its starting allegiance), `characters.md`, `geography.md` (all Seven
  Kingdoms plus Dorne and the Iron Islands, with travel times),
  `armies.md` (military strength and treasuries), `dragons.md`,
  `relationships.md` (who stands where with whom, including toward the
  player), `npc-agendas.md` (what each major character wants),
  `timeline.md` (backstory), `titles.md`. This is static baseline
  reference, not current state — `state.md` is what's actually true
  right now, and where anything that changes gets recorded.

## About the earlier version

This project started as a much heavier build: a deterministic Python/
SQLite engine (24 implementation specs) with MCP tools, commands, an RNG
service, and strict rule enforcement, so an AI game master could never
invent outcomes on its own. That turned out not to be what was wanted —
the whole point now is the opposite: Claude's own judgment *is* the
system. The old engine is preserved, unused, under
[`archive/deterministic-engine-v1/`](archive/deterministic-engine-v1/)
in case that level of rigor is ever wanted again.
