from bass import config
from bass.recommender import Context, completion_rate, feedback_penalty, rule_points, score_task, suggest


def task(task_id=1, category="mindfulness", difficulty=1, energy_required=1, social_level=1,
         activity_type="mastery"):
    return {"task_id": task_id, "name": f"task {task_id}", "category": category, "difficulty": difficulty,
            "energy_required": energy_required, "social_level": social_level, "duration_min": 5,
            "activity_type": activity_type}


def total_rule_points(t, log):
    return sum(points for points, _ in rule_points(t, log))


def test_low_energy_prefers_light_tasks(check_in):
    tired = {**check_in, "energy": 3}
    assert total_rule_points(task(energy_required=1), tired) - total_rule_points(task(energy_required=3), tired) == 5


def test_high_stress_prefers_calming_areas(check_in):
    stressed = {**check_in, "stress": 8}
    calm = score_task(task(category="mindfulness"), stressed, Context(recent_categories={"mindfulness"}))
    other = score_task(task(category="learning"), stressed, Context(recent_categories={"learning"}))
    assert calm.score > other.score
    assert "stressed" in calm.reason


def test_completion_rate_starts_at_half_and_follows_answers():
    assert completion_rate("social", {}) == 0.5
    assert completion_rate("social", {"social": (6, 6)}) == 0.8       # (6 + 2) / (6 + 4)
    assert completion_rate("social", {"social": (0, 6)}) == 0.2       # (0 + 2) / (6 + 4)


def test_preference_rewards_rate_not_volume(check_in):
    """An area tried often but rarely done must not beat one that is always done."""
    context = Context(category_history={"values": (5, 20), "creative": (3, 3)})
    picks = suggest([task(1, "values"), task(2, "creative")], check_in, context, k=1)
    assert picks[0].task["category"] == "creative"


def test_feedback_penalty_is_capped():
    assert feedback_penalty(1, {1: {"too_hard": 1, "not_relevant": 0}}) == config.TOO_HARD_PENALTY
    assert feedback_penalty(1, {1: {"too_hard": 9, "not_relevant": 9}}) == config.MAX_FEEDBACK_PENALTY


def test_not_relevant_task_drops_below_an_equal_task(check_in):
    tasks = [task(1, "social"), task(2, "social")]
    context = Context(feedback={1: {"too_hard": 0, "not_relevant": 1}})
    assert suggest(tasks, check_in, context, k=1)[0].task["task_id"] == 2


def test_recently_done_tasks_are_skipped(check_in):
    picks = suggest([task(1, "social"), task(2, "nature")], check_in, Context(recently_done={1}))
    assert [p.task["task_id"] for p in picks] == [2]


def test_one_suggestion_per_area(check_in):
    tasks = [task(1, "social"), task(2, "social"), task(3, "nature"), task(4, "values")]
    picks = suggest(tasks, check_in)
    assert len({p.task["category"] for p in picks}) == 3


def test_fills_up_when_few_areas_are_left(check_in):
    assert len(suggest([task(i, "social") for i in range(1, 5)], check_in)) == 3


def test_same_seed_same_suggestions(check_in):
    tasks = [task(i, area) for i, area in enumerate(["social", "nature", "values", "creative"] * 3, 1)]
    first = suggest(tasks, check_in, seed="user-2026-01-01")
    second = suggest(tasks, check_in, seed="user-2026-01-01")
    assert [s.task["task_id"] for s in first] == [s.task["task_id"] for s in second]


def test_model_probability_is_added(check_in):
    context = Context(probabilities={1: 0.5})
    with_model = score_task(task(1), check_in, context)
    without = score_task(task(1), check_in, Context())
    assert with_model.score - without.score == config.MODEL_WEIGHT * 0.5


def test_at_most_one_demanding_task(check_in):
    good_day = {**check_in, "mood": 8, "energy": 8}
    tasks = [task(1, "learning", difficulty=3), task(2, "values", difficulty=3),
             task(3, "environment", difficulty=3), task(4, "social"), task(5, "nature")]
    picks = suggest(tasks, good_day)
    assert sum(p.task["difficulty"] == 3 for p in picks) == 1
