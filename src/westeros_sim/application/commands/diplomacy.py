"""The `make_diplomatic_offer` command (docs/architecture.md §30-§32,
§40, Implementation Spec 013; §33's solvency check, Spec 015).

The first command whose effects reach `application.services.relationships`
— everything Specs 009-012 built (relationships, goals, knowledge, memory)
converges here: acceptance reads the recipient's relationship toward the
sender, and a successful offer writes it back, tied to the
`diplomatic_agreement` event, exactly as CLAUDE.md rule 3 and §11 require.

A `gold_promised` offer is checked for solvency *before* persuasion is
even evaluated — "Все обещания денег проверяют платежеспособность" (§15)
isn't a factor in the score, it's a precondition: a sender who can't
afford it can't make the offer at all. On acceptance, the gold actually
changes hands (`application.services.economy.transfer`), immediately,
between the two houses — no separate unpaid-debt ledger to track.
"""

from __future__ import annotations

import uuid

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.economy import check_solvency, transfer
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
)
from westeros_sim.domain.diplomacy import OfferTerms, evaluate_offer
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.rng import SimulationRNG

MAX_OBLIGATION_FROM_GOLD = 50.0
OBLIGATION_PER_GOLD = 1.0 / 10.0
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

        sender = session.get(CharacterRow, sender_id)
        sender_state = session.get(CharacterStateRow, sender_id)
        if sender is None or sender_state is None or not sender_state.alive:
            raise PreconditionError(f"{sender_id!r} cannot make offers: not alive or unknown")
        recipient_state = session.get(CharacterStateRow, recipient_id)
        if recipient_state is None or not recipient_state.alive:
            raise PreconditionError(
                f"{recipient_id!r} cannot receive offers: not alive or unknown"
            )

        if terms.gold_promised > 0:
            if sender.house_id is None or not check_solvency(
                tx, sender.house_id, terms.gold_promised
            ):
                raise PreconditionError(
                    f"{sender_id!r} cannot afford to promise {terms.gold_promised:g} gold"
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
        terms_payload = {
            "terms": terms.model_dump(),
            "persuasion_score": evaluation.persuasion_score,
        }

        offer_event = Event(
            id=f"evt_{uuid.uuid4().hex}",
            type="diplomatic_offer",
            occurred_on=occurred_on,
            actor_ids=(sender_id, recipient_id),
            payload=terms_payload,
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
            payload=terms_payload,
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
            recipient = session.get(CharacterRow, recipient_id)
            if recipient is not None and recipient.house_id is not None:
                # sender.house_id is guaranteed set here by the solvency
                # check above
                transfer(
                    tx,
                    from_house_id=sender.house_id,  # type: ignore[arg-type]
                    to_house_id=recipient.house_id,
                    amount=terms.gold_promised,
                    reason=f"Diplomatic gift from {sender_id} to {recipient_id}.",
                    source_event=agreement_event,
                )
            apply_relationship_change(
                tx,
                source_event=agreement_event,
                subject_id=sender_id,
                object_id=recipient_id,
                dimension="obligation",
                delta=min(terms.gold_promised * OBLIGATION_PER_GOLD, MAX_OBLIGATION_FROM_GOLD),
                reason=f"Committed to {recipient_id} alongside {terms.gold_promised:g} gold "
                "(§78: the promise is an ongoing political commitment, not just the payment).",
            )

        return CommandResult(
            status="success",
            observations=(f"{recipient_id} accepts the offer from {sender_id}.",),
            created_events=(offer_event, agreement_event),
        )
