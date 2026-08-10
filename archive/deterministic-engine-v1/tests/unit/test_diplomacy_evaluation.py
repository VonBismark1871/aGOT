from westeros_sim.domain.diplomacy import OfferTerms, evaluate_offer, proposal_utility


def test_empty_offer_is_always_rejected_regardless_of_relationship() -> None:
    """§32: a high roll can't make the impossible (here: nothing at all)
    happen."""
    evaluation = evaluate_offer(
        OfferTerms(),
        trust=100.0,
        respect=100.0,
        resentment=-100.0,
        random_roll=100.0,
    )
    assert evaluation.accepted is False


def test_gold_alone_cannot_substitute_for_an_impossible_ask() -> None:
    """Contribution from gold_promised is capped, so no amount of it can
    push an otherwise-hostile offer over the threshold on its own."""
    evaluation = evaluate_offer(
        OfferTerms(gold_promised=1_000_000.0),
        trust=-50.0,
        respect=-50.0,
        resentment=80.0,
        random_roll=0.0,
    )
    assert evaluation.accepted is False


def test_strong_relationship_and_good_terms_are_accepted() -> None:
    evaluation = evaluate_offer(
        OfferTerms(recognition=True, gold_promised=100.0),
        trust=30.0,
        respect=20.0,
        resentment=5.0,
        random_roll=5.0,
    )
    assert evaluation.accepted is True
    assert evaluation.persuasion_score >= 50.0


def test_high_resentment_can_sink_an_otherwise_good_offer() -> None:
    good_terms = OfferTerms(recognition=True, non_aggression=True, gold_promised=50.0)
    friendly = evaluate_offer(
        good_terms, trust=10.0, respect=10.0, resentment=0.0, random_roll=0.0
    )
    resentful = evaluate_offer(
        good_terms, trust=10.0, respect=10.0, resentment=80.0, random_roll=0.0
    )
    assert friendly.accepted is True
    assert resentful.accepted is False
    assert resentful.persuasion_score < friendly.persuasion_score


def test_breakdown_sums_to_the_score() -> None:
    evaluation = evaluate_offer(
        OfferTerms(recognition=True),
        trust=10.0,
        respect=5.0,
        resentment=2.0,
        random_roll=3.0,
        rhetorical_ability=1.0,
        leverage=1.0,
        contextual_pressure=1.0,
        ideological_resistance=1.0,
    )
    assert sum(evaluation.breakdown.values()) == evaluation.persuasion_score


def test_proposal_utility_increases_with_more_generous_terms() -> None:
    nothing = proposal_utility(OfferTerms())
    some_gold = proposal_utility(OfferTerms(gold_promised=50.0))
    everything = proposal_utility(
        OfferTerms(recognition=True, non_aggression=True, gold_promised=50.0)
    )
    assert nothing < some_gold < everything


def test_proposal_utility_from_gold_is_capped() -> None:
    modest = proposal_utility(OfferTerms(gold_promised=500.0))
    enormous = proposal_utility(OfferTerms(gold_promised=50_000.0))
    assert modest == enormous


def test_marriage_is_the_single_most_valuable_term() -> None:
    marriage = proposal_utility(OfferTerms(marriage_offered=True))
    title = proposal_utility(OfferTerms(title_offered="lord_of_the_tides"))
    gold_capped = proposal_utility(OfferTerms(gold_promised=50_000.0))
    assert marriage > title > gold_capped


def test_betrothal_is_worth_less_than_marriage() -> None:
    assert proposal_utility(OfferTerms(betrothal_offered=True)) < proposal_utility(
        OfferTerms(marriage_offered=True)
    )


def test_offer_with_only_a_title_is_not_empty() -> None:
    assert OfferTerms(title_offered="lord_of_the_tides").is_empty() is False


def test_offer_with_only_a_hostage_is_not_empty() -> None:
    assert OfferTerms(hostage_offered="some_character").is_empty() is False


def test_offer_with_only_a_military_pledge_is_not_empty() -> None:
    assert OfferTerms(military_support_pledged=True).is_empty() is False
    assert OfferTerms(fleet_support_pledged=True).is_empty() is False


def test_offer_with_only_a_prisoner_release_is_not_empty() -> None:
    assert OfferTerms(prisoner_released="some_character").is_empty() is False


def test_prisoner_release_contributes_to_proposal_utility() -> None:
    without = proposal_utility(OfferTerms())
    with_release = proposal_utility(OfferTerms(prisoner_released="some_character"))
    assert with_release > without


def test_a_generous_marriage_offer_can_overcome_mild_resentment() -> None:
    evaluation = evaluate_offer(
        OfferTerms(marriage_offered=True, recognition=True),
        trust=10.0,
        respect=10.0,
        resentment=10.0,
        random_roll=0.0,
    )
    assert evaluation.accepted is True
