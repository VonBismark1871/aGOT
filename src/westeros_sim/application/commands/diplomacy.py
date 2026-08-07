"""The `make_diplomatic_offer` command (docs/architecture.md §30-§32,
§40, Implementation Spec 013).

The first command whose effects reach `application.services.relationships`
— everything Specs 009-012 built (relationships, goals, knowledge, memory)
converges here: acceptance reads the recipient's relationship toward the
sender, and a successful offer writes it back, tied to the
`diplomatic_agreement` event, exactly as CLAUDE.md rule 3 and §11 require.
"""

from __future__ import annotations

import uuid

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
)
from westeros_sim.domain.diplomacy import OfferTerms, evaluate_offer
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.rng import SimulationRNG

GOLD_TO_OBLIGATION_RATE = 1.0 / 10.0
MAX_OBLIGATION_FROM_GOLD = 50.0
ACCEPTANCE_TRUST_GAIN = 8.0
ACCEPTANCE_RESPECT_GAIN = 5.0


class MakeDiplomaticOfferHandler(CommandHandler[Command]):
    """`payload`: `{"recipient_id": str, "terms": {...}}`, `terms` shaped
    like `OfferTerms`. The sender is `command.actor_id`."""

    def handle(self, command: Command, tx: SqlAlchemyWorldTransaction) -> CommandResult:
        session = tx.session
        sender_id = command.actor_id
        recipient_id = command.payload["recipient_id"]
        terms = OfferTerms.model_validate(command.payload.get("terms", {}))

        if recipient_id == sender_id:
            raise PreconditionError("cannot make a diplomatic offer to yourself")

        sender_state = session.get(CharacterStateRow, sender_id)
        if sender_state is None or not sender_state.alive:
            raise PreconditionError(f"{sender_id!r} cannot make offers: not alive or unknown")
        recipient_state = session.get(CharacterStateRow, recipient_id)
        if recipient_state is None or not recipient_state.alive:
            raise PreconditionError(
                f"{recipient_id!r} cannot receive offers: not alive or unknown"
            )

        relationship = get_relationship(tx, recipient_id, sender_id)
        trust = relationship.trust if relationship else 0.0
        respect = relationship.respect if relationship else 0.0
        resentment = relationship.resentment if relationship else 0.0

        rng = SimulationRNG(tx.campaign_seed)
        stream = rng.open_stream("diplomacy", world_revision=tx.world_revision)
        random_roll = stream.uniform(-10.0, 10.0)

        evaluation = evaluate_offer(
            terms, trust=trust, respect=respect, resentment=resentment, random_roll=random_roll
        )

        clock = SqlAlchemyWorldClock(session)
        occurred_on = clock.current_date

        offer_event = Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="diplomatic_offer",
            occurred_on=occurred_on,
            actor_ids=(sender_id, recipient_id),
            payload={"terms": terms.model_dump(), "persuasion_score": evaluation.persuasion_score},
        )
        tx.append_event(offer_event)

        if not evaluation.accepted:
            rejection_event = Event(
                id=f"evt_{uuid.uuid4().hex}",
                type="diplomatic_offer_rejected",
                occurred_on=occurred_on,
                actor_ids=(sender_id, recipient_id),
                payload={"persuasion_score": evaluation.persuasion_score},
            )
            tx.append_event(rejection_event)
            return CommandResult(
                status="failure",
                observations=(f"{recipient_id} rejects the offer from {sender_id}.",),
                created_events=(offer_event, rejection_event),
            )

        agreement_event = Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="diplomatic_agreement",
            occurred_on=occurred_on,
            actor_ids=(sender_id, recipient_id),
            payload={"terms": terms.model_dump(), "persuasion_score": evaluation.persuasion_score},
        )
        tx.append_event(agreement_event)

        if terms.recognition or terms.non_aggression:
            apply_relationship_change(
                tx,
                source_event=agreement_event,
                subject_id=recipient_id,
                object_id=sender_id,
                dimension="trust",
                delta=ACCEPTANCE_TRUST_GAIN,
                reason=f"Accepted a diplomatic offer from {sender_id}.",
            )
            apply_relationship_change(
                tx,
                source_event=agreement_event,
                subject_id=recipient_id,
                object_id=sender_id,
                dimension="respect",
                delta=ACCEPTANCE_RESPECT_GAIN,
                reason=f"Accepted a diplomatic offer from {sender_id}.",
            )

        if terms.gold_promised > 0:
            apply_relationship_change(
                tx,
                source_event=agreement_event,
                subject_id=sender_id,
                object_id=recipient_id,
                dimension="obligation",
                delta=min(terms.gold_promised * GOLD_TO_OBLIGATION_RATE, MAX_OBLIGATION_FROM_GOLD),
                reason=f"Promised {recipient_id} {terms.gold_promised:g} gold.",
            )

        return CommandResult(
            status="success",
            observations=(f"{recipient_id} accepts the offer from {sender_id}.",),
            created_events=(offer_event, agreement_event),
        )
