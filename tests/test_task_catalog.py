from collections import Counter

from bass.task_catalog import ACTIVITY_TYPES, CATEGORIES, TASKS


def test_task_names_are_unique():
    names = [t[0] for t in TASKS]
    assert len(names) == len(set(names))


def test_every_task_has_valid_attributes():
    for name, cat, diff, energy, social, duration, kind in TASKS:
        assert cat in CATEGORIES, name
        assert diff in (1, 2, 3) and energy in (1, 2, 3) and social in (1, 2, 3), name
        assert duration > 0, name
        assert kind in ACTIVITY_TYPES, name


def test_every_category_is_populated():
    counts = Counter(t[1] for t in TASKS)
    assert set(counts) == set(CATEGORIES)
    assert min(counts.values()) >= 6


def test_attribute_ranges_are_used():
    """Each level 1-3 must occur, otherwise the rules and the model cannot use the attribute."""
    for idx in (2, 3, 4):
        assert {t[idx] for t in TASKS} == {1, 2, 3}
