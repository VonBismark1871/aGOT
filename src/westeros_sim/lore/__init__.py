"""Lore compiler: validates `data/lore_src/**/*.yaml` and compiles it into
read-only `lore.sqlite` (docs/architecture.md §54-§57, Implementation
Spec 004).

`scenarios` (Spec 005) reads the compiled `lore.sqlite` via `loader.py` to
bootstrap a new `campaign.sqlite`.
"""

from westeros_sim.lore.compiler import LoreBundle, LoreValidationError, compile_lore

__all__ = ["LoreBundle", "LoreValidationError", "compile_lore"]
