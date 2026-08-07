"""MCP server: the only interface Claude's game-master agent is allowed to
call (docs/architecture.md §39-§52).

Tool handlers here must do nothing but translate an MCP call into an
`application.commands` or `application.queries` invocation — no game
rules, no SQL, no generic state mutation tools (CLAUDE.md rules 1-3).
Populated by Implementation Spec 007. This skeleton only reserves the
package.
"""
