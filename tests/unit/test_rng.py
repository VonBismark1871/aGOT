from hypothesis import given
from hypothesis import strategies as st

from westeros_sim.simulation.rng import SimulationRNG


def test_same_seed_state_and_calls_reproduce_the_same_rolls() -> None:
    rng_a = SimulationRNG(campaign_seed=93847291)
    rng_b = SimulationRNG(campaign_seed=93847291)

    stream_a = rng_a.open_stream("diplomacy", world_revision=1842)
    stream_b = rng_b.open_stream("diplomacy", world_revision=1842)

    rolls_a = [stream_a.percent_roll() for _ in range(5)]
    rolls_b = [stream_b.percent_roll() for _ in range(5)]

    assert rolls_a == rolls_b


def test_different_campaign_seed_changes_the_rolls() -> None:
    stream_a = SimulationRNG(campaign_seed=1).open_stream("diplomacy", world_revision=1)
    stream_b = SimulationRNG(campaign_seed=2).open_stream("diplomacy", world_revision=1)

    rolls_a = [stream_a.percent_roll() for _ in range(10)]
    rolls_b = [stream_b.percent_roll() for _ in range(10)]

    assert rolls_a != rolls_b


def test_different_world_revision_changes_the_rolls() -> None:
    rng = SimulationRNG(campaign_seed=42)
    stream_1 = rng.open_stream("diplomacy", world_revision=1)
    stream_2 = rng.open_stream("diplomacy", world_revision=2)

    rolls_1 = [stream_1.percent_roll() for _ in range(10)]
    rolls_2 = [stream_2.percent_roll() for _ in range(10)]

    assert rolls_1 != rolls_2


def test_different_stream_names_are_independent() -> None:
    rng = SimulationRNG(campaign_seed=42)
    diplomacy = rng.open_stream("diplomacy", world_revision=1)
    battle = rng.open_stream("battle", world_revision=1)

    diplomacy_rolls = [diplomacy.percent_roll() for _ in range(10)]
    battle_rolls = [battle.percent_roll() for _ in range(10)]

    assert diplomacy_rolls != battle_rolls


def test_percent_roll_is_in_range() -> None:
    stream = SimulationRNG(campaign_seed=7).open_stream("diplomacy", world_revision=1)
    for _ in range(200):
        value = stream.percent_roll()
        assert 1 <= value <= 100


def test_randint_respects_bounds() -> None:
    stream = SimulationRNG(campaign_seed=7).open_stream("battle", world_revision=1)
    for _ in range(200):
        value = stream.randint(3, 5)
        assert 3 <= value <= 5


def test_uniform_respects_bounds() -> None:
    stream = SimulationRNG(campaign_seed=7).open_stream("battle", world_revision=1)
    for _ in range(200):
        value = stream.uniform(0.0, 1.0)
        assert 0.0 <= value <= 1.0


def test_choice_only_returns_provided_options() -> None:
    options = ["support_jace", "remain_neutral", "support_daemon", "defect_to_greens"]
    stream = SimulationRNG(campaign_seed=7).open_stream("npc_ai", world_revision=1)
    for _ in range(50):
        assert stream.choice(options) in options


def test_choice_rejects_empty_sequence() -> None:
    stream = SimulationRNG(campaign_seed=7).open_stream("npc_ai", world_revision=1)
    try:
        stream.choice([])
    except ValueError:
        pass
    else:
        raise AssertionError("expected ValueError")


def test_stream_records_every_roll() -> None:
    stream = SimulationRNG(campaign_seed=7).open_stream("diplomacy", world_revision=5)
    first = stream.percent_roll()
    second = stream.randint(1, 6)

    assert [r.value for r in stream.rolls] == [first, second]
    assert [r.index for r in stream.rolls] == [0, 1]
    assert all(r.stream == "diplomacy" and r.world_revision == 5 for r in stream.rolls)


@given(
    seed=st.integers(min_value=0, max_value=2**32 - 1),
    revision=st.integers(min_value=0, max_value=100_000),
    stream_name=st.sampled_from(["diplomacy", "battle", "espionage", "npc_ai"]),
)
def test_reproducibility_holds_for_arbitrary_seed_revision_stream(
    seed: int, revision: int, stream_name: str
) -> None:
    rolls_a = [
        SimulationRNG(seed).open_stream(stream_name, world_revision=revision).percent_roll()
        for _ in range(1)
    ]
    rolls_b = [
        SimulationRNG(seed).open_stream(stream_name, world_revision=revision).percent_roll()
        for _ in range(1)
    ]
    assert rolls_a == rolls_b
