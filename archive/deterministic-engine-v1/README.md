# Archived: deterministic engine prototype

This is the first version of this project: a deterministic Python/SQLite
game engine (24 implementation specs) that Claude drove through a narrow
set of MCP tools — commands, an RNG service, invariant checks, and
knowledge-filtered queries. It's preserved here, not deleted, in case the
project ever wants that level of mechanical rigor again.

The active project has moved to a much lighter approach: Claude narrates
the story directly in chat, using the plain files under `../../story/`
as its only context. See the repo root `CLAUDE.md` and `README.md`.

## Reviving this

Everything here is self-contained — nothing outside this folder depends
on it.

```bash
cd archive/deterministic-engine-v1
uv sync
uv run westeros lore compile
uv run pytest
scripts/play   # launches the old game-master agent through the westeros MCP server
```

The old MCP config lives at `.mcp.json` in this folder and the old
game-master subagent at `agents/game-master.md` — both need to be copied
back to the repo root (`.mcp.json`, `.claude/agents/game-master.md`) to
actually wire the MCP server and agent back into a Claude Code session.
`docs/architecture.md` here is the full design doc this engine was built
from.
