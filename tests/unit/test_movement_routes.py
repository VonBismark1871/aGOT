from westeros_sim.domain.movement.routes import RouteEdge, RouteGraph


def _graph() -> RouteGraph:
    return RouteGraph(
        [
            RouteEdge("a_b", "a", "b", ("ship", "dragon"), {"ship": 1.0, "dragon": 0.2}),
            RouteEdge("b_c", "b", "c", ("horse",), {"horse": 2.0}),
            RouteEdge("a_c", "a", "c", ("dragon",), {"dragon": 1.0}),
        ]
    )


def test_direct_edge_is_found() -> None:
    plan = _graph().shortest_path("a", "b")
    assert plan is not None
    assert plan.hops == ("a", "b")
    assert plan.total_days == 0.2  # fastest mode (dragon) wins when mode is unspecified


def test_specific_mode_is_honored() -> None:
    plan = _graph().shortest_path("a", "b", mode="ship")
    assert plan is not None
    assert plan.total_days == 1.0
    assert plan.modes_used == ("ship",)


def test_mode_unavailable_anywhere_in_the_graph_is_unreachable() -> None:
    graph = RouteGraph([RouteEdge("b_c", "b", "c", ("horse",), {"horse": 2.0})])
    assert graph.shortest_path("b", "c", mode="dragon") is None


def test_multi_hop_path_is_found_when_shorter_than_direct() -> None:
    # a->c direct is 1.0 days by dragon; a->b->c is 0.2 + 2.0 = 2.2, so
    # direct should win
    plan = _graph().shortest_path("a", "c")
    assert plan is not None
    assert plan.hops == ("a", "c")
    assert plan.total_days == 1.0


def test_multi_hop_path_wins_when_actually_shorter() -> None:
    graph = RouteGraph(
        [
            RouteEdge("a_b", "a", "b", ("horse",), {"horse": 1.0}),
            RouteEdge("b_c", "b", "c", ("horse",), {"horse": 1.0}),
            RouteEdge("a_c", "a", "c", ("horse",), {"horse": 10.0}),
        ]
    )
    plan = graph.shortest_path("a", "c")
    assert plan is not None
    assert plan.hops == ("a", "b", "c")
    assert plan.total_days == 2.0


def test_unreachable_destination_returns_none() -> None:
    graph = RouteGraph([RouteEdge("a_b", "a", "b", ("horse",), {"horse": 1.0})])
    assert graph.shortest_path("a", "z") is None


def test_same_origin_and_destination_is_a_zero_day_trip() -> None:
    plan = _graph().shortest_path("a", "a")
    assert plan is not None
    assert plan.hops == ("a",)
    assert plan.total_days == 0.0


def test_graph_is_undirected() -> None:
    graph = _graph()
    forward = graph.shortest_path("a", "b", mode="ship")
    backward = graph.shortest_path("b", "a", mode="ship")
    assert forward is not None and backward is not None
    assert forward.total_days == backward.total_days


def test_allowed_modes_excludes_dragon_for_an_army() -> None:
    # unrestricted, a->b is fastest by dragon (0.2 days); an army
    # restricted to {"horse", "ship"} has to use the slower ship instead
    plan = _graph().shortest_path("a", "b", allowed_modes=("horse", "ship"))
    assert plan is not None
    assert plan.total_days == 1.0
    assert plan.modes_used == ("ship",)


def test_allowed_modes_can_make_a_dragon_only_edge_unreachable() -> None:
    graph = RouteGraph([RouteEdge("a_c", "a", "c", ("dragon",), {"dragon": 1.0})])
    assert graph.shortest_path("a", "c", allowed_modes=("horse", "ship")) is None


def test_allowed_modes_is_ignored_when_mode_is_also_given() -> None:
    plan = _graph().shortest_path("a", "b", mode="dragon", allowed_modes=("horse", "ship"))
    assert plan is not None
    assert plan.modes_used == ("dragon",)


def test_neighbors_of_returns_directly_connected_locations() -> None:
    neighbors = _graph().neighbors_of("a")
    assert set(neighbors) == {"b", "c"}


def test_neighbors_of_is_undirected() -> None:
    # "b_c" is declared from_id="b", to_id="c" — "c" must still see "b"
    # as a neighbor, same as `RouteGraph`'s undirected shortest_path
    assert "b" in _graph().neighbors_of("c")


def test_neighbors_of_an_isolated_location_is_empty() -> None:
    assert _graph().neighbors_of("nowhere") == []
