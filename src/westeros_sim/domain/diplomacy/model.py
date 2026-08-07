"""Diplomatic offer terms (docs/architecture.md §30-§31).

`recognition` is what the *recipient* is being asked to concede (political
legitimacy — §78's "recognize me as my mother's heir"); `non_aggression`
and `gold_promised` are what the *sender* commits to in exchange. Only
three of §31's twelve listed term types are modeled — the rest each need
a system that doesn't exist yet: `marriage`/`betrothal` needs a marriage
system, `land`/`title` needs the fuller Titles system (§28) beyond
`title_holders`, `military_support`/`fleet_support` needs Spec 016,
`hostage`/`prisoner_exchange` needs a prisoners system, `secret_clause`
needs Intrigue. Add them here as their systems land — don't fake them.
"""

from __future__ import annotations

import pydantic


class OfferTerms(pydantic.BaseModel):
    model_config = pydantic.ConfigDict(frozen=True)

    recognition: bool = False
    non_aggression: bool = False
    gold_promised: float = pydantic.Field(default=0.0, ge=0.0)

    def is_empty(self) -> bool:
        """§32: a persuasion roll can't make the impossible happen — an
        offer asking for nothing and giving nothing is the one case this
        module can already recognize as structurally empty, regardless of
        how favorable the relationship is."""
        return not self.recognition and not self.non_aggression and self.gold_promised == 0.0
