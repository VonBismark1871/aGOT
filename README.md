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

Implemented so far (see `docs/architecture.md` §95 for the full spec
sequence):

- **Spec 001 — Project Skeleton**: package layout, tooling, core
  interfaces (`Command`, `CommandHandler`, `Query`, `WorldTransaction`,
  `Event`, `WorldClock`).
- **Spec 002 — Campaign Database**: SQLAlchemy models, the concrete
  `SqlAlchemyWorldTransaction`, the invariant checker, and Alembic
  migrations.
- **Spec 003 — Deterministic RNG**: `SimulationRNG`, seeded per campaign
  with named, revision-scoped streams.
- **Spec 004 — Lore Compiler**: `data/lore_src/` YAML → `lore.sqlite`,
  seeded with the vertical-slice roster (`uv run westeros lore compile`).
- **Spec 005 — Scenario System**: `data/scenarios/gullet_jace_survives`
  bootstraps a playable starting campaign
  (`uv run westeros campaign new gullet_jace_survives -o campaign.sqlite`).
- **Spec 006 — Movement and Time**: `travel` + `advance_time` commands —
  routes, activities, and the scheduler.
- **Spec 007 — MCP Server**: `observe_current_scene`, `get_player_status`,
  `query_known_character`, `query_known_location`, `travel`,
  `advance_time` served over stdio (`uv run westeros mcp serve`).
- **Spec 008 — Claude Play Profile**: `scripts/play` launches a Claude
  Code session as the restricted `game-master` agent (no Write/Edit/Bash,
  only the six MCP tools above), bootstrapping a campaign first if none
  exists.
- **Spec 009 — Relationship System**: directed, multidimensional,
  explained relationships (`application.services.relationships`) — no
  MCP tool writes them; not yet wired into any command's effects.
- **Spec 010 — NPC Goal System**: the `Goal` model and a deterministic
  candidate-action evaluator (`domain.goals.evaluate_candidate_actions`),
  reproducing the blueprint's own worked example; not yet run on a
  schedule (that's Spec 014).
- **Spec 011 — Knowledge System**: claims (world truth) vs. beliefs (what
  a character thinks), with the Viserys alive/dead flagship case wired
  end to end through `query_known_character` and the MCP tool.
- **Spec 012 — Memory**: subjective, per-character interpretations of
  events plus real weighted retrieval (relevance + salience +
  relationship + recency, no vector DB) — reproduces the blueprint's
  Corlys/Baela worked example.
- **Spec 013 — Diplomacy**: `make_diplomatic_offer` — deterministic
  acceptance from relationship + offer value + an RNG roll, the first
  command that actually changes relationships.
- **Spec 014 — Autonomous Simulation**: the strategic tick — NPCs with a
  `"be_at"` goal travel toward it on their own, every 3 days, with no
  player command. Verified: 30 days of silence moves Addam of Hull from
  Hull to Dragonstone unassisted.
- **Spec 015 — Economy**: house treasuries (`gold`, `monthly_income`,
  `monthly_expenses`); `spend`/`deposit`/`transfer` are the only way gold
  moves, and `spend` refuses to go negative. `make_diplomatic_offer` now
  checks solvency before evaluating a `gold_promised` offer and actually
  transfers the gold on acceptance. The monthly upkeep tick applies every
  house's net income/expenses every 30 days with no player command, same
  pattern as the strategic tick. All six lore houses in
  `gullet_jace_survives` now have real starting treasuries, House
  Velaryon running a deficit after the Gullet cost it its fleet.
- **Spec 016 — Military**: armies (six troop types, morale/supplies/
  fatigue/cohesion) and dragons (identity/state split, same pattern as
  characters) with a deterministic battle resolver — same power-ratio-
  plus-roll shape as diplomacy's persuasion score, so the simulation
  decides the winner, never Claude. `raise_army`, `move_army` (marches by
  horse/ship, never by dragon), and `engage_battle` (a dragon joins only
  if it's ridden by that army's commander and present at the battle) are
  now MCP tools, alongside a `query_known_army` lookup and `armies_present`
  on the location/scene queries. `gullet_jace_survives` starts with two
  post-Gullet garrisons and all five lore dragons docked at their riders.
  This completes every Implementation Spec through §95 (001-016).
- **Spec 017 — Expanded Diplomacy**: `make_diplomatic_offer` now covers
  8 of §31's 12 term types — title grants (`transfer_title`, CLAUDE.md
  rule 3's own named example of an AI-forbidden domain function, now
  real), marriage/betrothal, sending a diplomatic hostage, and
  military/fleet support pledges — each checked for a real precondition
  before persuasion is evaluated, and each with a real effect on
  acceptance. `land`, `secret_clause`, and `prisoner_exchange` stay
  documented gaps (no territory system, no Intrigue secrecy, no battle
  captures yet).
- **Spec 018 — Intrigue**: `start_assassination_plot` — not
  `kill_character`, which stays a forbidden-to-AI domain function per
  CLAUDE.md rule 3/§41, reached only from a plot that actually succeeds.
  A plot ticks every 5 days via `advance_time`: each tick either exposes
  it (target never learns, never harmed) or advances progress; reaching
  full progress only means one final attempt is made, which can still
  fail. `query_known_plot` only answers for a plot the player sponsors
  or participates in — there's no way to see anyone else's plots.
- **Spec 019 — Espionage, Secrets, and Rumors**: `start_spy_mission`
  covers 5 of 7 espionage objectives with real effects —
  `discover_army`, `discover_secret`, `observe_person`, `sabotage`,
  `spread_rumor` — each delivering its result directly in the completion
  event. `Secret`/`SecretKnowledge` stay a genuinely separate table from
  `Claim`/`Belief`: no tool can list what secrets exist, only look up
  one the querying character already learned. An exposed spy risks
  capture, reusing the same `held_by_house_id` field a diplomatic
  hostage uses. `intercept_letters`/`recruit_agent` are rejected rather
  than faked.
- **Spec 020 — NPC Autonomy Expansion**: the strategic tick grows from
  one goal type (`be_at`) to four — `improve_relationship` (a goodwill
  offer, same formula `make_diplomatic_offer` uses), `eliminate_rival`
  (sponsors a real assassination plot), `raise_army` (a modest
  home-guard, once) — all routed through the exact same commands a
  player would use, entirely on their own via `advance_time`. This is
  what turns the world from a sandbox where only the player acts into
  one where other houses actually pursue their own agendas.
  `query_known_threats` (new) is how the player learns of a *resolved*
  plot against them without already knowing its id — an active one
  stays invisible, matching how a real target only learns of a foiled
  attempt afterward. `gullet_jace_survives` now gives Aemond Targaryen a
  real `eliminate_rival` goal against Jacaerys — Fire & Blood's own
  plot, mechanically real: verified end to end that 60 days of pure
  `advance_time`, no player commands at all, produces three separate
  autonomous assassination attempts against the player character.
- **Spec 021 — `speak_to`**: a lightweight conversation command — checks
  speaker and listener are alive and share a location, then records a
  `meeting` event with an optional free-text `topic`. No relationship
  change, no knowledge gained, nothing else — by construction, not
  convention, so it can never become a back door around "no LLM output
  as authoritative state." It exists purely so Claude has a real event to
  narrate a conversation onto; any actual outcome (a persuaded ally, new
  information) still requires `make_diplomatic_offer`, `start_spy_
  mission`, or whatever tool owns that consequence.
- **Spec 022 — Sieges**: a location's military controller
  (`controlling_house_id`, seeded from each house's seat, deliberately
  campaign state rather than lore) can now change hands. `start_siege`
  targets a hostile-held location once the field is clear of enemy
  armies (`engage_battle` first if not); each 7-day tick wears down a
  flat per-location-type fortification figure with the besieger's own
  `effective_power` — the same formula `engage_battle` uses — while the
  besieging army pays for it in supplies and morale, the same way a
  march does, so an unsustainable siege breaks on its own from
  attrition. Capturing a location is deliberately decoupled from the
  Titles system: it only ever changes who militarily holds the location,
  never `title_holders` — a de facto/de jure split a Dance of the
  Dragons game should have. There's no separate "lift siege" command:
  marching the besieging army away with the existing `move_army` ends it
  voluntarily. Verified end to end against the real scenario: House
  Velaryon besieging House Hightower's seat at Oldtown (a politically
  consistent Blacks-vs-Greens target, not an arbitrary fixture) captures
  it after 90 days of `advance_time`, alongside the rest of the world
  — an autonomous plot, a character's journey — still running
  undisturbed in the same call.
- **Spec 023 — Battle Captures and Prisoner Exchange**: a routed loser's
  commander can now be captured — a chance, not a certainty, drawn from
  the same `"battle"` RNG stream `engage_battle` already uses, alongside
  the fight itself and each dragon's wound check. Capture writes
  `character_state.held_by_house_id`, the same field a diplomatic
  hostage or captured spy already uses; `make_diplomatic_offer` gained a
  `prisoner_released` term — release a captive your own house holds — as
  real prisoner exchange for the term diplomacy previously only
  documented as a gap. Release still goes through the ordinary
  persuasion pipeline, not an automatic freebie. Verified end to end:
  House Velaryon overwhelming Aemond Targaryen's token force captures
  him (`commander_captured`, `held_by_house_id` set); a `prisoner_
  released` offer for him is correctly rejected, since there's no
  built-up trust between them to draw on — the same mechanism gating
  every other diplomatic offer.
- **Spec 024 — Marriage Consequences and Multi-Hop Rumor Spread**: the
  last two gaps explicitly flagged when marriage and rumors first
  shipped. A married couple (not merely betrothed) gets a chance to
  conceive every ~90 days, entirely on its own — a child is a real new
  `CharacterRow`, with `father_id`/`mother_id` recorded, a house
  inherited from a parent, and a name drawn from a small fixed pool.
  When a title-holder dies, `succession_law` (copied from lore at
  bootstrap) decides what happens to their titles: only "male-preference
  cognatic primogeniture" has an automatic heir — a living child
  inherits, son over elder daughter — everything else (conquest,
  designated heir, no heir) leaves the title vacant, same as `prince_
  of_dragonstone`'s own deliberate scenario vacancy. Rumors now spread
  hop by hop across the travel graph over several ticks instead of
  sitting at one location forever, growing less reliable — lower
  confidence, higher distortion — with each hop, capped at 3. Verified
  end to end: Jacaerys marrying Baela Targaryen produces "Aemon
  Velaryon" with correct parentage and house, fully queryable; a
  `spread_rumor` mission targeting Driftmark reaches Dragonstone on its
  own within 120 days, visibly degraded; and a real assassination
  automatically transfers the target's primogeniture title to their
  heir.

## Playing

```bash
scripts/play                        # gullet_jace_survives, as jacaerys_velaryon
scripts/play gullet_jace_survives corlys_velaryon  # any scenario, any in-play character id
```

## Development

```bash
uv sync
uv run pytest
uv run ruff check .
uv run westeros version

# apply migrations to a campaign.sqlite in the current directory
uv run alembic upgrade head

# ...or point at a specific file
WESTEROS_DATABASE_URL="sqlite:///./my-campaign.sqlite" uv run alembic upgrade head

# validate and compile data/lore_src/ into data/lore.sqlite
uv run westeros lore compile

# bootstrap a new campaign from the gullet_jace_survives scenario
uv run westeros campaign new gullet_jace_survives -o campaign.sqlite

# run the game-master MCP server over stdio
uv run westeros mcp serve --campaign campaign.sqlite --player jacaerys_velaryon
```
