"""Persistence layer: SQLAlchemy models, repositories, and the concrete
`WorldTransaction` adapter backing `campaign.sqlite`.

Implements the ports declared in `domain` (`WorldClock`, `WorldTransaction`)
against SQLite. Populated starting with Implementation Spec 002
(docs/architecture.md §95) — this skeleton only reserves the package.
"""
