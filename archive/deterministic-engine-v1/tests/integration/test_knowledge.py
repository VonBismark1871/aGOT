"""Implementation Spec 011's flagship regression test: Viserys the
Younger's world truth is alive (and captive); Jacaerys's *belief* is that
he's dead. `query_known_character`, called as Jacaerys, must surface the
belief — never the truth — while direct DB access still shows the truth.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from sqlalchemy.orm import Session

from westeros_sim.application.services.knowledge import get_belief, get_claim
from westeros_sim.lore.compiler import compile_lore
from westeros_sim.mcp.context import GameSession
from westeros_sim.mcp.queries import query_known_character
from westeros_sim.mcp.server import build_server
from westeros_sim.persistence.engine import create_campaign_engine
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.scenarios.loader import bootstrap_campaign_from_scenario

REPO_ROOT = Path(__file__).resolve().parents[2]
LORE_SRC = REPO_ROOT / "data" / "lore_src"
SCENARIO_DIR = REPO_ROOT / "data" / "scenarios" / "gullet_jace_survives"


def _bootstrap(tmp_path) -> GameSession:
    lore_path = tmp_path / "lore.sqlite"
    compile_lore(LORE_SRC, lore_path)
    campaign_path = tmp_path / "campaign.sqlite"

    engine = create_campaign_engine(campaign_path)
    bootstrap_campaign_from_scenario(SCENARIO_DIR, lore_path, engine)
    return GameSession(engine=engine, player_character_id="jacaerys_velaryon")


def test_world_truth_says_viserys_is_alive(tmp_path) -> None:
    game = _bootstrap(tmp_path)
    with Session(game.engine) as session:
        state = session.get(CharacterStateRow, "viserys_the_younger")
        assert state.alive is True

        claim = get_claim(session, "claim_viserys_alive")
        assert claim is not None
        assert claim.value is True  # world truth: he's alive


def test_jacaerys_believes_viserys_is_dead(tmp_path) -> None:
    game = _bootstrap(tmp_path)
    with Session(game.engine) as session:
        belief = get_belief(session, "jacaerys_velaryon", "claim_viserys_alive")
        assert belief is not None
        assert belief.believed_value is False
        assert belief.confidence == 0.8
        assert belief.source == "battle_survivors"


def test_query_known_character_surfaces_belief_not_truth(tmp_path) -> None:
    game = _bootstrap(tmp_path)
    result = query_known_character(game, "viserys_the_younger")
    assert result["alive"] is False  # what Jacaerys believes
    # location_id is not knowledge-filtered yet (documented limitation) —
    # it still reflects the true location. What matters here is that the
    # one field this spec explicitly filters (alive) never leaks the truth.


def test_query_known_character_through_the_mcp_tool(tmp_path) -> None:
    """Same assertion, but through the actual registered MCP tool, the
    way Claude would call it — not the underlying function directly."""
    game = _bootstrap(tmp_path)
    server = build_server(game)
    result = asyncio.run(
        server.call_tool("query_known_character", {"character_id": "viserys_the_younger"})
    )
    payload = json.loads(result.content[0].text)
    assert payload["alive"] is False


def test_a_character_with_no_belief_has_no_information(tmp_path) -> None:
    """A character asking about a claim nobody ever told them an opinion
    on gets `None` (unknown), not a silent fallback to the truth."""
    game = _bootstrap(tmp_path)
    # corlys_velaryon has no recorded belief about claim_viserys_alive
    game_as_corlys = GameSession(engine=game.engine, player_character_id="corlys_velaryon")
    result = query_known_character(game_as_corlys, "viserys_the_younger")
    assert result["alive"] is None


def test_characters_without_a_seeded_claim_still_return_true_state(tmp_path) -> None:
    """Documented limitation: only claim-backed predicates are
    knowledge-filtered. Everyone else's `alive` is still world truth."""
    game = _bootstrap(tmp_path)
    result = query_known_character(game, "corlys_velaryon")
    assert result["alive"] is True
