"""Diplomatic offer terms (docs/architecture.md §30-§31).

`recognition` is what the *recipient* is being asked to concede (political
legitimacy — §78's "recognize me as my mother's heir"); everything else
is what the *sender* commits to in exchange. §31 lists twelve term types;
`land` and `secret_clause` still aren't modeled — `land` needs a
territory system beyond title holding, and `secret_clause` needs
Intrigue's secrecy machinery. Add them here as their systems land —
don't fake them.

`prisoner_released` (Implementation Spec 023) is real prisoner exchange,
one direction at a time: a battle's `commander_captured` (§35) now gives
a house something concrete to hold and release, the same
`character_state.held_by_house_id` field a diplomatic `hostage_offered`
already uses, just arrived at through capture instead of a voluntary
send. A full two-way swap is two of these — each side sends the other
an offer releasing what they hold — not a single bilateral term; nothing
here needs to model an atomic trade to make "exchange" real.
"""

from __future__ import annotations

import pydantic


class OfferTerms(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    recognition: bool = False
    non_aggression: bool = False
    gold_promised: float = pydantic.Field(default=0.0, ge=0.0)
    title_offered: str | None = None
    """A title_id the sender currently holds and is offering to transfer
    to the recipient on acceptance (§28's title_holders, §31's "title")."""
    marriage_offered: bool = False
    """Sender proposes marriage between sender and recipient, effective
    immediately on acceptance (§31)."""
    betrothal_offered: bool = False
    """Sender proposes a betrothal — a future-marriage commitment,
    weaker than `marriage_offered` (doesn't marry them now, and nothing
    yet advances a betrothal into a marriage on its own)."""
    hostage_offered: str | None = None
    """A character_id from the sender's own house the sender is offering
    to send to live at the recipient's court as a diplomatic hostage
    (§31's "hostage" — a voluntary guarantee, not a captured prisoner)."""
    military_support_pledged: bool = False
    fleet_support_pledged: bool = False
    """A political commitment to support the recipient militarily/navally
    when called on — recorded as a pledge (an event plus an obligation
    toward the recipient), not an immediate army/fleet movement. Nothing
    here calls `move_army` automatically (§31's "military_support"/
    "fleet_support" is a dynastic promise, not a scheduled deployment)."""
    prisoner_released: str | None = None
    """A character_id currently held captive by the sender's own house
    (`character_state.held_by_house_id`) that the sender is offering to
    set free on acceptance — real prisoner exchange (§31), not a
    voluntary hostage the way `hostage_offered` is."""

    def is_empty(self) -> bool:
        """§32: a persuasion roll can't make the impossible happen — an
        offer asking for nothing and giving nothing is the one case this
        module can already recognize as structurally empty, regardless of
        how favorable the relationship is."""
        return not (
            self.recognition
            or self.non_aggression
            or self.gold_promised > 0.0
            or self.title_offered is not None
            or self.marriage_offered
            or self.betrothal_offered
            or self.hostage_offered is not None
            or self.military_support_pledged
            or self.fleet_support_pledged
            or self.prisoner_released is not None
        )
