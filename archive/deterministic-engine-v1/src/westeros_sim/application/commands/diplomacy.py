"""The `make_diplomatic_offer` command (docs/architecture.md §30-§32,
§40, Implementation Spec 013; §33's solvency check, Spec 015; §31's
title/marriage/betrothal/hostage/military-pledge terms, Spec 017).

The first command whose effects reach `application.services.relationships`
— everything Specs 009-012 built (relationships, goals, knowledge, memory)
converges here: acceptance reads the recipient's relationship toward the
sender, and a successful offer writes it back, tied to the
`diplomatic_agreement` event, exactly as CLAUDE.md rule 3 and §11 require.

Every term with a real, checkable precondition (`gold_promised`'s
solvency, §15; `title_offered`'s "you can't offer what you don't hold";
`marriage_offered`/`betrothal_offered`'s "not already married";
`hostage_offered`'s "they're actually yours to send"; `prisoner_
released`'s "your house actually holds them captive", Spec 023) is
validated *before* persuasion is even evaluated — none of it is a
factor in the score, it's a precondition an impossible offer can't buy
its way past with a good roll. Acceptance applies each accepted term's
real effect immediately (`transfer`, `transfer_title`, `create_marriage`/
`create_betrothal`, `send_hostage`, `release_prisoner`) — no separate
unresolved-promise ledger to track.
"""

from __future__ import annotations

import uuid

from westeros_sim.application.commands.base import Command, CommandHandler, CommandResult
from westeros_sim.application.services.economy import check_solvency, transfer
from westeros_sim.application.services.hostages import send_hostage
from westeros_sim.application.services.marriages import (
    create_betrothal,
    create_marriage,
    get_active_marriage,
)
from westeros_sim.application.services.prisoners import release_prisoner
from westeros_sim.application.services.relationships import (
    apply_relationship_change,
    get_relationship,
)
from westeros_sim.application.services.titles import get_title_holder, transfer_title
from westeros_sim.domain.diplomacy import OfferTerms, evaluate_offer
from westeros_sim.domain.errors import PreconditionError
from westeros_sim.domain.events import Event
from westeros_sim.persistence.clock import SqlAlchemyWorldClock
from westeros_sim.persistence.models.characters import CharacterRow, CharacterStateRow
from westeros_sim.persistence.transactions import SqlAlchemyWorldTransaction
from westeros_sim.simulation.family import schedule_next_family_tick
from westeros_sim.simulation.rng import SimulationRNG

MAX_OBLIGATION_FROM_GOLD = 50.0
OBLIGATION_PER_GOLD = 1.0 / 10.0
ACCEPTANCE_TRUST_GAIN = 8.0
ACCEPTANCE_RESPECT_GAIN = 5.0
MARRIAGE_AFFECTION_GAIN = 25.0
BETROTHAL_AFFECTION_GAIN = 10.0
HOSTAGE_TRUST_GAIN = 12.0
MILITARY_PLEDGE_OBLIGATION_GAIN = 15.0
PRISONER_RELEASE_TRUST_GAIN = 18.0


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

        if terms.title_offered is not None:
            holder = get_title_holder(tx, terms.title_offered)
            if holder is None or holder.holder_character_id != sender_id:
                raise PreconditionError(
                    f"{sender_id!r} does not hold title {terms.title_offered!r} "
                    "and cannot offer it"
                )

        if terms.marriage_offered or terms.betrothal_offered:
            for character_id in (sender_id, recipient_id):
                if get_active_marriage(tx, character_id) is not None:
                    raise PreconditionError(f"{character_id!r} is already married")

        if terms.hostage_offered is not None:
            recipient_character = session.get(CharacterRow, recipient_id)
            if (
                sender.house_id is None
                or recipient_character is None
                or recipient_character.house_id is None
            ):
                raise PreconditionError(
                    "a hostage can only be sent between characters who belong to a house"
                )
            hostage_character = session.get(CharacterRow, terms.hostage_offered)
            hostage_state = session.get(CharacterStateRow, terms.hostage_offered)
            if (
                hostage_character is None
                or hostage_state is None
                or not hostage_state.alive
                or hostage_character.house_id != sender.house_id
            ):
                raise PreconditionError(
                    f"{terms.hostage_offered!r} does not belong to {sender_id!r}'s "
                    "house and cannot be sent as its hostage"
                )
            if hostage_state.held_by_house_id is not None:
                raise PreconditionError(f"{terms.hostage_offered!r} is already held elsewhere")

        if terms.prisoner_released is not None:
            prisoner_state = session.get(CharacterStateRow, terms.prisoner_released)
            if (
                sender.house_id is None
                or prisoner_state is None
                or not prisoner_state.alive
                or prisoner_state.held_by_house_id != sender.house_id
            ):
                raise PreconditionError(
                    f"{sender_id!r}'s house does not hold {terms.prisoner_released!r} captive"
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

        if terms.title_offered is not None:
            transfer_title(
                tx,
                title_id=terms.title_offered,
                from_character_id=sender_id,
                to_character_id=recipient_id,
                source_event=agreement_event,
            )

        if terms.marriage_offered or terms.betrothal_offered:
            create = create_marriage if terms.marriage_offered else create_betrothal
            marriage_row = create(
                tx, spouse_a_id=sender_id, spouse_b_id=recipient_id, source_event=agreement_event
            )
            if terms.marriage_offered:
                # a betrothal is only a future commitment — heirs are a
                # married couple's consequence, not a betrothed one's
                # (Implementation Spec 024)
                schedule_next_family_tick(
                    tx.session, after=occurred_on, marriage_id=marriage_row.id
                )
            gain = MARRIAGE_AFFECTION_GAIN if terms.marriage_offered else BETROTHAL_AFFECTION_GAIN
            reason = f"{'Married' if terms.marriage_offered else 'Betrothed'} to {sender_id}."
            for subject_id, object_id in ((sender_id, recipient_id), (recipient_id, sender_id)):
                apply_relationship_change(
                    tx,
                    source_event=agreement_event,
                    subject_id=subject_id,
                    object_id=object_id,
                    dimension="affection",
                    delta=gain,
                    reason=reason,
                )

        if terms.hostage_offered is not None:
            recipient = session.get(CharacterRow, recipient_id)
            send_hostage(
                tx,
                character_id=terms.hostage_offered,
                sender_house_id=sender.house_id,  # type: ignore[arg-type]
                to_house_id=recipient.house_id,  # type: ignore[union-attr,arg-type]
                to_location_id=recipient_state.location_id,  # type: ignore[arg-type]
                source_event=agreement_event,
            )
            apply_relationship_change(
                tx,
                source_event=agreement_event,
                subject_id=recipient_id,
                object_id=sender_id,
                dimension="trust",
                delta=HOSTAGE_TRUST_GAIN,
                reason=f"{sender_id} sent {terms.hostage_offered} as a hostage.",
            )

        if terms.military_support_pledged or terms.fleet_support_pledged:
            what = "military" if terms.military_support_pledged else "fleet"
            apply_relationship_change(
                tx,
                source_event=agreement_event,
                subject_id=sender_id,
                object_id=recipient_id,
                dimension="obligation",
                delta=MILITARY_PLEDGE_OBLIGATION_GAIN,
                reason=f"Pledged {what} support to {recipient_id}.",
            )

        if terms.prisoner_released is not None:
            release_prisoner(
                tx,
                character_id=terms.prisoner_released,
                releasing_house_id=sender.house_id,  # type: ignore[arg-type]
                source_event=agreement_event,
            )
            apply_relationship_change(
                tx,
                source_event=agreement_event,
                subject_id=recipient_id,
                object_id=sender_id,
                dimension="trust",
                delta=PRISONER_RELEASE_TRUST_GAIN,
                reason=f"{sender_id} released {terms.prisoner_released} back to freedom.",
            )

        return CommandResult(
            status="success",
            observations=(f"{recipient_id} accepts the offer from {sender_id}.",),
            created_events=(offer_event, agreement_event),
        )
