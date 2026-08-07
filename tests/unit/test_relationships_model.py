from westeros_sim.domain.relationships import MAX_VALUE, MIN_VALUE, RELATIONSHIP_DIMENSIONS, clamp


def test_dimensions_match_the_blueprint() -> None:
    assert RELATIONSHIP_DIMENSIONS == (
        "affection",
        "trust",
        "respect",
        "fear",
        "obligation",
        "resentment",
    )


def test_clamp_leaves_in_range_values_untouched() -> None:
    assert clamp(0.0) == 0.0
    assert clamp(42.0) == 42.0
    assert clamp(-42.0) == -42.0


def test_clamp_caps_at_bounds() -> None:
    assert clamp(1000.0) == MAX_VALUE
    assert clamp(-1000.0) == MIN_VALUE
    assert clamp(MAX_VALUE) == MAX_VALUE
    assert clamp(MIN_VALUE) == MIN_VALUE
