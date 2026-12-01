from bass import simulation


def test_small_simulation_runs_and_is_repeatable():
    first = simulation.run(n_people=4, seed=1, training_seed=2)
    second = simulation.run(n_people=4, seed=1, training_seed=2)
    assert first == second
    assert set(first) == {"Random", "Rules only", "BASS", "BASS + model"}
    for people in first.values():
        assert len(people) == 4
        assert all(0 <= p["completion_rate"] <= 1 for p in people)


def test_social_avoidance_can_be_switched_off():
    import random
    person = simulation.make_person(random.Random(1), social_avoidance=False)
    assert person.social_avoidance == 0.0
    results = simulation.run(n_people=3, seed=1, training_seed=2, social_avoidance=False)
    assert set(results) == {"Random", "Rules only", "BASS", "BASS + model"}
