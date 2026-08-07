"""The MCP server's per-process context (docs/architecture.md §82).

One `GameSession` per running game-master process: which campaign save
it's bound to, and which character the connected player is playing.
Neither changes over the process's lifetime — a new campaign or a
different player character means a new server process.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Engine


@dataclass(frozen=True)
class GameSession:
    engine: Engine
    player_character_id: str
