"""Choosing today's suggestions.

Every task gets a score made of a few simple, explainable parts:

    score = 1 (starting point)
          + rule points        how well the task fits today's check-in
          + variety bonus      +1 if its category was not suggested this week
          + preference points  how often this person completes tasks in this category
          + model points       3 x predicted probability of completion (only if a model exists)
          - feedback penalty   if the person said this task was too hard or not relevant

The highest-scoring tasks are suggested, one per category, so the three
suggestions always come from three different areas of life, and at most one
of them is a demanding task (difficulty 3).

This module only calculates; it does not read or write the database. That
keeps it easy to test, and the same code is used by the terminal app, the
web dashboard and the simulation.
"""

import random
from dataclasses import dataclass, field

from bass import config

DEFAULT_REASON = "a gentle option for today"


@dataclass
class Context:
    """What the recommender knows about the person besides today's check-in."""
    recently_done: set = field(default_factory=set)        # task ids completed in the last few days
    recent_categories: set = field(default_factory=set)    # categories suggested this past week
    category_history: dict = field(default_factory=dict)   # category -> (completed, answered)
    feedback: dict = field(default_factory=dict)           # task id -> {"too_hard": n, "not_relevant": n}
    probabilities: dict | None = None                      # task id -> model probability, if a model exists


@dataclass
class Suggestion:
    task: dict
    score: float
    reason: str
    parts: dict                 # the score broken into its parts, for transparency
    predicted_prob: float | None = None


# ---------------------------------------------------------------------------
# Score parts
# ---------------------------------------------------------------------------

def rule_points(task, log):
    """Points from comparing the task with today's check-in.

    Returns a list of (points, reason). Reasons are shown to the user, so they
    are written in plain words. Penalties have no reason because they are never
    the reason a task is suggested.
    """
    mood, energy, stress = log["mood"], log["energy"], log["stress"]
    sleep, social, exercise = log["sleep_hours"], log["social_interaction"], log["exercise_minutes"]
    category = task["category"]
    points = []

    # Energy: low-energy days call for light tasks.
    if energy <= 4 and task["energy_required"] == 1:
        points.append((3, "fits your low energy today"))
    if energy <= 4 and task["energy_required"] == 3:
        points.append((-2, None))
    if sleep is not None and sleep < 6 and task["energy_required"] == 3:
        points.append((-1, None))

    # Good days are a chance for something bigger or more productive.
    if energy >= 7 and mood >= 6 and task["difficulty"] == 3:
        points.append((1, "you have energy for something bigger today"))
    if mood >= 5 and energy >= 5 and stress <= 6 and task["activity_type"] in ("mastery", "both") \
            and category in ("learning", "environment", "values"):
        points.append((1, "a good day to make progress on something"))

    # Stress: calming and caring activities.
    if stress >= 7 and category in ("mindfulness", "selfcare", "nature"):
        points.append((3, "can help when you are feeling stressed"))

    # Little social contact today: tasks that involve other people.
    if social <= 2 and task["social_level"] >= 2:
        points.append((2, "you have not had much contact with people today"))

    # Little movement today.
    if exercise < 15 and category == "movement":
        points.append((2, "you have not moved much today"))
    if exercise < 15 and category == "nature":
        points.append((1, "gets you outside and moving a little"))

    # Low mood: easy starts and enjoyable activities.
    if mood <= 4 and task["difficulty"] == 1:
        points.append((2, "easy to start when your mood is low"))
    if mood <= 4 and task["activity_type"] in ("pleasure", "both"):
        points.append((1, "enjoyable activities can lift a low mood"))

    return points


def completion_rate(category, category_history):
    """How often this person completes tasks in this category.

    Starts at 50% (PRIOR_DONE out of PRIOR_TRIED) and moves toward the real
    rate as answers come in, so one or two answers cannot swing it too far.
    """
    done, answered = category_history.get(category, (0, 0))
    return (done + config.PRIOR_DONE) / (answered + config.PRIOR_TRIED)


def preference_points(category, category_history):
    """Positive for categories the person usually completes, negative for ones they usually skip."""
    starting_rate = config.PRIOR_DONE / config.PRIOR_TRIED
    return config.PREFERENCE_WEIGHT * (completion_rate(category, category_history) - starting_rate)


def feedback_penalty(task_id, feedback):
    """Lower the score of tasks the person marked as too hard or not relevant."""
    counts = feedback.get(task_id, {})
    penalty = (config.TOO_HARD_PENALTY * counts.get("too_hard", 0)
               + config.NOT_RELEVANT_PENALTY * counts.get("not_relevant", 0))
    return min(penalty, config.MAX_FEEDBACK_PENALTY)


# ---------------------------------------------------------------------------
# Scoring and choosing
# ---------------------------------------------------------------------------

def score_task(task, log, context):
    rules = rule_points(task, log)
    rule_total = sum(points for points, _ in rules)
    variety = config.VARIETY_BONUS if task["category"] not in context.recent_categories else 0.0
    preference = preference_points(task["category"], context.category_history)
    penalty = feedback_penalty(task["task_id"], context.feedback)

    prob = context.probabilities.get(task["task_id"]) if context.probabilities else None
    model = config.MODEL_WEIGHT * prob if prob is not None else 0.0

    score = 1 + rule_total + variety + preference + model - penalty

    # The reason shown is the strongest positive rule; otherwise another positive part.
    positive_rules = sorted((r for r in rules if r[0] > 0 and r[1]), key=lambda r: -r[0])
    if positive_rules:
        reason = positive_rules[0][1]
    elif preference > 0.5:
        reason = "you often complete tasks like this"
    elif variety:
        reason = "something different from this week"
    else:
        reason = DEFAULT_REASON

    parts = {"rules": rule_total, "variety": variety, "preference": round(preference, 2),
             "model": round(model, 2), "feedback": -penalty if penalty else 0.0}
    return Suggestion(task, score, reason, parts, prob)


def suggest(tasks, log, context=None, k=None, seed=None):
    """Today's suggestions: the best-scoring tasks, at most one per category
    and at most one demanding task.

    `seed` makes the result repeatable (the app uses the user and the date), so
    asking twice on the same day gives the same list. It only matters for tasks
    with exactly equal scores; it lets equally good tasks take turns across days.
    """
    context = context or Context()
    k = k or config.SUGGESTIONS_PER_DAY
    rng = random.Random(seed)

    scored = [score_task(t, log, context) for t in tasks if t["task_id"] not in context.recently_done]
    scored.sort(key=lambda s: (-s.score, rng.random()))

    chosen, used_categories = [], set()
    for s in scored:
        demanding = s.task["difficulty"] == 3
        if demanding and any(c.task["difficulty"] == 3 for c in chosen):
            continue
        if s.task["category"] not in used_categories:
            chosen.append(s)
            used_categories.add(s.task["category"])
        if len(chosen) == k:
            return chosen

    # Fewer categories than k (for example after hiding many tasks): fill with the next best.
    for s in scored:
        if len(chosen) == k:
            break
        if all(s is not c for c in chosen):
            chosen.append(s)
    return chosen
