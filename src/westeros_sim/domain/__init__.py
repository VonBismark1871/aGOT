"""Domain layer: rules, entities, and interfaces the rest of the engine
implements or calls.

This package must never import from `application`, `persistence`, `mcp`,
`simulation`, or `cli` — see CLAUDE.md "Layering". Bounded contexts such as
characters, houses, diplomacy, and military are added here starting with
Implementation Spec 002 (docs/architecture.md §95); this skeleton only
carries the cross-cutting primitives every context will build on.
"""
