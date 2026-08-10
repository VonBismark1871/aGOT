"""MCP server: the only interface Claude's game-master agent is allowed to
call (docs/architecture.md §39-§52, §82, Implementation Spec 007).

Tool handlers here do nothing but translate an MCP call into a
`persistence`/`application.commands`/`application.queries` invocation —
no game rules, no raw SQL beyond what `persistence.repositories` already
exposes, no generic state mutation tools (CLAUDE.md rules 1-3).
"""

from westeros_sim.mcp.context import GameSession
from westeros_sim.mcp.server import build_server

__all__ = ["GameSession", "build_server"]
