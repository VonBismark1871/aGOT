"""Application layer: commands and queries the MCP and CLI adapters call.

Depends on `domain` only. Concrete command/query handlers for each bounded
context (travel, speak_to, make_diplomatic_offer, ...) are added starting
with Implementation Spec 002+ (docs/architecture.md §95); this skeleton
only carries the base contracts every handler will implement.
"""
