"""Enforces CLAUDE.md's layering rule with a test instead of just a
docstring: `domain/` must never import from `application`, `persistence`,
`mcp`, `simulation`, or `cli`.
"""

from __future__ import annotations

import ast
from pathlib import Path

FORBIDDEN_FOR_DOMAIN = {"application", "persistence", "mcp", "simulation", "cli"}

SRC_ROOT = Path(__file__).resolve().parents[2] / "src" / "westeros_sim"


def _imported_top_level_modules(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(), filename=str(path))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                modules.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module and node.level == 0:
                parts = node.module.split(".")
                if parts[0] == "westeros_sim" and len(parts) > 1:
                    modules.add(parts[1])
    return modules


def test_domain_does_not_import_outer_layers() -> None:
    domain_dir = SRC_ROOT / "domain"
    violations: list[str] = []
    for path in domain_dir.rglob("*.py"):
        imported = _imported_top_level_modules(path)
        forbidden = imported & FORBIDDEN_FOR_DOMAIN
        if forbidden:
            violations.append(f"{path.relative_to(SRC_ROOT)} imports {sorted(forbidden)}")
    assert not violations, "domain/ must not depend on outer layers:\n" + "\n".join(violations)
