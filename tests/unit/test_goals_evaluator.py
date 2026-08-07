from westeros_sim.domain.goals import CandidateAction, Goal, evaluate_candidate_actions


def _goal(**overrides) -> Goal:
    payload = {
        "id": "goal_1",
        "character_id": "addam_of_hull",
        "type": "dominant_concern",
        "priority": 1.0,
        "utility": 1.0,
    }
    payload.update(overrides)
    return Goal(**payload)


def test_reproduces_the_blueprint_worked_example() -> None:
    """docs/architecture.md §13: SUPPORT_JACE 72, REMAIN_NEUTRAL 51,
    SUPPORT_DAEMON 39, DEFECT_TO_GREENS 11 — a single dominant goal with
    priority=utility=1.0 makes each candidate's contribution equal to the
    doc's own utility number, so the ranking and scores match exactly."""
    goal = _goal()
    candidates = [
        CandidateAction("SUPPORT_JACE", {goal.id: 72.0}),
        CandidateAction("REMAIN_NEUTRAL", {goal.id: 51.0}),
        CandidateAction("SUPPORT_DAEMON", {goal.id: 39.0}),
        CandidateAction("DEFECT_TO_GREENS", {goal.id: 11.0}),
    ]

    ranked = evaluate_candidate_actions("addam_of_hull", [goal], candidates)

    assert [(a.type, a.score) for a in ranked] == [
        ("SUPPORT_JACE", 72.0),
        ("REMAIN_NEUTRAL", 51.0),
        ("SUPPORT_DAEMON", 39.0),
        ("DEFECT_TO_GREENS", 11.0),
    ]


def test_weights_by_priority_times_utility() -> None:
    high = _goal(id="preserve_house", priority=1.0, utility=0.8)
    low = _goal(id="personal_glory", priority=0.2, utility=0.5)

    # action A only serves the high-priority goal; action B only the low one
    action_a = CandidateAction("SECURE_HOUSE", {"preserve_house": 1.0})
    action_b = CandidateAction("SEEK_GLORY", {"personal_glory": 1.0})

    ranked = evaluate_candidate_actions("addam_of_hull", [high, low], [action_a, action_b])

    assert ranked[0].type == "SECURE_HOUSE"
    assert ranked[0].score == 1.0 * 0.8 * 1.0
    assert ranked[1].score == 0.2 * 0.5 * 1.0


def test_inactive_goals_are_ignored() -> None:
    active = _goal(id="g_active", status="active", priority=0.5, utility=0.5)
    completed = _goal(id="g_done", status="completed", priority=1.0, utility=1.0)

    action = CandidateAction("ACT", {"g_active": 1.0, "g_done": 1.0})
    [scored] = evaluate_candidate_actions("addam_of_hull", [active, completed], [action])

    assert scored.contributions == {"g_active": 0.25}
    assert "g_done" not in scored.contributions


def test_other_characters_goals_are_ignored() -> None:
    mine = _goal(character_id="addam_of_hull", id="g1", priority=1.0, utility=1.0)
    someone_elses = _goal(character_id="alyn_of_hull", id="g2", priority=1.0, utility=1.0)

    action = CandidateAction("ACT", {"g1": 10.0, "g2": 10.0})
    [scored] = evaluate_candidate_actions("addam_of_hull", [mine, someone_elses], [action])

    assert scored.score == 10.0


def test_candidate_referencing_unknown_goal_id_contributes_nothing() -> None:
    goal = _goal()
    action = CandidateAction("ACT", {"nonexistent_goal": 99.0})
    [scored] = evaluate_candidate_actions("addam_of_hull", [goal], [action])
    assert scored.score == 0.0
    assert scored.contributions == {}


def test_negative_contribution_can_rank_an_action_last() -> None:
    goal = _goal(priority=1.0, utility=1.0)
    good = CandidateAction("HELPS", {goal.id: 1.0})
    bad = CandidateAction("HURTS", {goal.id: -1.0})

    ranked = evaluate_candidate_actions("addam_of_hull", [goal], [bad, good])
    assert [a.type for a in ranked] == ["HELPS", "HURTS"]


def test_ranking_is_deterministic_across_repeated_calls() -> None:
    goal = _goal()
    candidates = [
        CandidateAction("A", {goal.id: 10.0}),
        CandidateAction("B", {goal.id: 20.0}),
        CandidateAction("C", {goal.id: 15.0}),
    ]
    first = evaluate_candidate_actions("addam_of_hull", [goal], candidates)
    second = evaluate_candidate_actions("addam_of_hull", [goal], candidates)
    assert [a.type for a in first] == [a.type for a in second] == ["B", "C", "A"]
