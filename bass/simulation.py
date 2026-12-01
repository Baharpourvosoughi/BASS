"""A small simulation for comparing ways of choosing suggestions.

We create made-up people. Each person has their own traits, for example how
much they like each area of life, how much they avoid social tasks, and how
much doing an activity lifts their mood the next day. Because we invented
these people, we know the "true" answer for each of them, which real data
can never give us.

Each person then lives 60 days four times, once with each way of choosing
suggestions (a "policy"):

    Random        three random tasks from the library
    Rules only    BASS's rules for today's check-in, nothing learned
    BASS          rules + the person's own completion rate per area + variety
    BASS + model  as BASS, plus the completion model. The model is trained on a
                  different group of made-up people, so it has never seen the
                  people it is tested on (as with a new user in real life).

Fair comparison: a person's days (sleep, stress, luck) are generated once and
reused for every policy, so any difference comes from the policy.

The simulation's numbers are reasonable guesses, not measurements. It tests
the logic of the system, not how real people behave.

To see how much a result depends on one of these guesses, run(...) can switch
off social avoidance (everyone finds social tasks as easy as other tasks).
"""

import random
from dataclasses import dataclass

import numpy as np

from sklearn.linear_model import LogisticRegression

from bass.model import predict_probabilities
from bass.recommender import Context, suggest
from bass.task_catalog import CATEGORIES, TASKS

DAYS = 60
LIBRARY = [
    {"task_id": i + 1, "name": name, "category": category, "difficulty": difficulty,
     "energy_required": energy, "social_level": social, "duration_min": minutes, "activity_type": kind}
    for i, (name, category, difficulty, energy, social, minutes, kind) in enumerate(TASKS)
]
AREAS = list(CATEGORIES)


@dataclass
class Person:
    """The hidden truth about one made-up person."""
    base_mood: float
    activation: float        # next-day mood gain per completed activity
    motivation: float        # general tendency to complete activities
    social_avoidance: float  # how much harder social tasks are for this person
    likes: dict              # how much the person likes each area (positive = likes it)


def make_person(rng, social_avoidance=True):
    person = Person(
        base_mood=rng.gauss(5.0, 0.8),
        activation=rng.gauss(0.30, 0.15),
        motivation=rng.gauss(0.3, 0.5),
        social_avoidance=max(0.0, rng.gauss(0.3, 0.3)),
        likes={area: rng.gauss(0.0, 0.7) for area in AREAS},
    )
    if not social_avoidance:
        person.social_avoidance = 0.0  # set after drawing, so everything else stays the same
    return person


def make_days(rng):
    """The parts of each day that do not depend on the suggestions."""
    return [{"sleep": round(min(10, max(4, rng.gauss(7, 1))), 1),
             "stress": min(10, max(1, round(rng.gauss(4.5, 1.8)))),
             "exercise": rng.choice([0, 0, 5, 10, 15, 20, 30, 45, 60]),
             "social": rng.randint(1, 5),
             "mood_noise": rng.gauss(0, 0.9),
             "energy_noise": rng.gauss(0, 1.0),
             "luck": [rng.random() for _ in LIBRARY]}   # decides completion, same for every policy
            for _ in range(DAYS)]


def chance_of_completing(person, check_in, task):
    """True probability that this person completes this task today (a logistic model)."""
    z = (person.motivation
         + 0.15 * (check_in["mood"] - 5) + 0.20 * (check_in["energy"] - 5) - 0.12 * (check_in["stress"] - 5)
         - 0.50 * (task["difficulty"] - 2) - 0.35 * (task["energy_required"] - 2)
         - person.social_avoidance * (task["social_level"] - 1)
         + person.likes[task["category"]])
    if check_in["energy"] <= 4 and task["energy_required"] == 3:
        z -= 0.8
    return 1 / (1 + np.exp(-z))


# ---------------------------------------------------------------------------
# Policies
# ---------------------------------------------------------------------------

def policy_random(check_in, context, day_seed):
    return random.Random(day_seed).sample(LIBRARY, 3)


def policy_rules_only(check_in, context, day_seed):
    rules_context = Context(recently_done=context.recently_done)  # no history, no preferences
    return [s.task for s in suggest(LIBRARY, check_in, rules_context, seed=day_seed)]


def policy_bass(check_in, context, day_seed):
    return [s.task for s in suggest(LIBRARY, check_in, context, seed=day_seed)]


def make_policy_with_model(model):
    def policy_bass_with_model(check_in, context, day_seed):
        context.probabilities = predict_probabilities(model, check_in, LIBRARY)
        return [s.task for s in suggest(LIBRARY, check_in, context, seed=day_seed)]
    return policy_bass_with_model


POLICIES = {"Random": policy_random, "Rules only": policy_rules_only, "BASS": policy_bass}


# ---------------------------------------------------------------------------
# Living through the days
# ---------------------------------------------------------------------------

def live(person, days, policy, training_rows=None):
    """Run one person through all days with one policy. Returns a summary of what happened.

    If `training_rows` is a list, every suggestion is added to it as
    (model features, completed) so it can be used to train the model.
    """
    mood = person.base_mood
    completed_yesterday = 0
    done_on = {}            # task id -> last day it was completed
    suggested_on = {}       # area -> last day it was suggested
    area_history = {}       # area -> (completed, answered)
    completed_areas, shown, moods = [], 0, []

    for day, d in enumerate(days):
        mood = (person.base_mood + 0.4 * (mood - person.base_mood) + 0.4 * (d["sleep"] - 7)
                + 0.01 * d["exercise"] - 0.3 * (d["stress"] - 5)
                + person.activation * completed_yesterday + d["mood_noise"])
        check_in = {"mood": int(np.clip(round(mood), 1, 10)),
                    "energy": int(np.clip(round(5 + 0.5 * (d["sleep"] - 7) + 0.3 * (mood - 5)
                                                - 0.15 * (d["stress"] - 5) + d["energy_noise"]), 1, 10)),
                    "stress": d["stress"], "sleep_hours": d["sleep"],
                    "social_interaction": d["social"], "exercise_minutes": d["exercise"]}
        moods.append(check_in["mood"])

        context = Context(
            recently_done={t for t, last in done_on.items() if day - last <= 3},
            recent_categories={a for a, last in suggested_on.items() if 0 < day - last <= 7},
            category_history=dict(area_history))
        tasks = policy(check_in, context, day_seed=day * 7919 + int(person.base_mood * 1000))

        completed_yesterday = 0
        for task in tasks:
            shown += 1
            area = task["category"]
            suggested_on[area] = day
            completed = d["luck"][task["task_id"] - 1] < chance_of_completing(person, check_in, task)
            if training_rows is not None:
                training_rows.append(([check_in["mood"], check_in["energy"], check_in["stress"],
                                       task["difficulty"], task["energy_required"], task["social_level"]],
                                      int(completed)))
            done, answered = area_history.get(area, (0, 0))
            area_history[area] = (done + completed, answered + 1)
            if completed:
                completed_yesterday += 1
                done_on[task["task_id"]] = day
                completed_areas.append(area)

    top_area_share = (max(completed_areas.count(a) for a in AREAS) / len(completed_areas)
                      if completed_areas else 0.0)
    return {"completion_rate": len(completed_areas) / shown,
            "top_area_share": top_area_share,
            "mood_last_two_weeks": float(np.mean(moods[-14:]))}


def train_model_on_other_people(n_people, seed, social_avoidance=True):
    """Train the completion model on a separate group who received random suggestions."""
    rng = random.Random(seed)
    rows = []
    for _ in range(n_people):
        live(make_person(rng, social_avoidance), make_days(rng), policy_random, training_rows=rows)
    X, y = zip(*rows)
    return LogisticRegression(max_iter=1000).fit(list(X), list(y))


def run(n_people=150, seed=7, training_seed=99, social_avoidance=True):
    """Simulate n_people under every policy. Returns {policy: list of per-person summaries}.

    social_avoidance=False gives everyone zero social avoidance, to check how
    much the results depend on that assumption.
    """
    policies = dict(POLICIES)
    policies["BASS + model"] = make_policy_with_model(
        train_model_on_other_people(n_people, training_seed, social_avoidance))

    rng = random.Random(seed)
    people = [(make_person(rng, social_avoidance), make_days(rng)) for _ in range(n_people)]
    return {name: [live(person, days, policy) for person, days in people] for name, policy in policies.items()}
