import pydantic
import pytest

from westeros_sim.domain.knowledge import Belief, Claim


def test_claim_is_frozen() -> None:
    claim = Claim(
        id="claim_viserys_alive",
        subject_id="viserys_the_younger",
        predicate="alive",
        value=True,
        description="Viserys the Younger is alive, held captive.",
    )
    with pytest.raises(pydantic.ValidationError):
        claim.value = False  # type: ignore[misc]


def test_belief_confidence_bounds() -> None:
    Belief(
        character_id="jacaerys_velaryon",
        claim_id="claim_viserys_alive",
        believed_value=False,
        confidence=0.8,
        source="battle_survivors",
    )
    with pytest.raises(pydantic.ValidationError):
        Belief(
            character_id="jacaerys_velaryon",
            claim_id="claim_viserys_alive",
            believed_value=False,
            confidence=1.5,
            source="battle_survivors",
        )
