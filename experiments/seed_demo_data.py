"""Create a demo database filled with synthetic (made-up) data.

It imitates one person using BASS every day: a check-in, three suggestions
from the real recommender, and an answer for each suggestion.

Two patterns are planted on purpose, so the "Mood over time" screen has
something to find and we can check that it finds it:
  1. Activation: each completed activity raises next-day mood a little.
  2. A stressful period in the middle, with higher stress and lower mood.

This is NOT real data and says nothing about real people.
It is written to data/demo.db and never touches your own data.

The demo always ends on the same date (DEMO_END_DATE), so it gives the same
numbers on every computer and every day. (The mood formula has a weekend
effect, so moving the dates would change the results.)

Usage:
    python experiments/seed_demo_data.py            # 90 days ending on DEMO_END_DATE
    python experiments/seed_demo_data.py --days 60
Then open the app on it:
    BASS_DB_PATH=data/demo.db python main.py
"""

import argparse
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from bass import config, db  # noqa: E402
from bass.recommender import suggest  # noqa: E402
from bass.service import build_context  # noqa: E402

ACTIVATION_EFFECT = 0.35            # next-day mood points per completed activity
STRESSFUL_PERIOD = (0.45, 0.65)     # from 45% to 65% of the way through the period
DEMO_END_DATE = date(2026, 12, 1)   # fixed, so the demo is the same every time


def make_check_in(rng, day, yesterday_mood, completed_yesterday, stressful):
    """One synthetic check-in. More sleep and exercise help; stress hurts."""
    sleep = round(rng.uniform(5.0, 9.0), 1)
    exercise = rng.choice([0, 5, 10, 15, 20, 30, 40, 45, 60])
    stress = rng.randint(6, 10) if stressful else rng.randint(2, 8)
    weekend = 1.0 if day.weekday() >= 5 else 0.0

    mood = (4.5
            + 0.45 * (sleep - 6.5)
            + 0.025 * exercise
            - 0.35 * (stress - 5)
            + weekend
            + 0.3 * (yesterday_mood - 5)                 # moods carry over between days
            + ACTIVATION_EFFECT * completed_yesterday    # planted pattern 1
            - (1.0 if stressful else 0.0)                # planted pattern 2
            + rng.uniform(-1.0, 1.0))
    energy = 4.5 + 0.5 * (sleep - 6.5) + 0.02 * exercise - 0.25 * (stress - 5) + rng.uniform(-1.0, 1.0)

    return {"mood": max(1, min(10, round(mood))), "energy": max(1, min(10, round(energy))),
            "stress": stress, "sleep_hours": sleep, "social_interaction": rng.randint(1, 5),
            "exercise_minutes": exercise}


def chance_of_completing(log, task):
    """Made-up probability of completing a task, given the day and the task."""
    p = (0.55 + 0.04 * (log["mood"] - 5) + 0.05 * (log["energy"] - 5) - 0.04 * (log["stress"] - 5)
         - 0.08 * (task["difficulty"] - 2) - 0.06 * (task["energy_required"] - 2)
         - 0.04 * (task["social_level"] - 1))
    if log["energy"] <= 4 and task["energy_required"] == 3:
        p -= 0.15
    return max(0.05, min(0.95, p))


def create_demo(path, n_days=90, seed=42, end=None):
    rng = random.Random(seed)
    if path.exists():
        path.unlink()  # always start from an empty demo database
    db.init_db(path)
    user_id = db.get_default_user_id(path)
    tasks = db.get_tasks(path=path)

    end = end or DEMO_END_DATE
    start = end - timedelta(days=n_days - 1)
    stress_from, stress_to = int(STRESSFUL_PERIOD[0] * n_days), int(STRESSFUL_PERIOD[1] * n_days)

    yesterday_mood, completed_yesterday, total, done = 5, 0, 0, 0
    for i in range(n_days):
        day = start + timedelta(days=i)
        log = make_check_in(rng, day, yesterday_mood, completed_yesterday, stress_from <= i < stress_to)
        db.save_daily_log(user_id, log, log_date=day.isoformat(), path=path)

        context = build_context(user_id, today=day, path=path)
        completed_today = 0
        for s in suggest(tasks, log, context, seed=f"{user_id}-{day}"):
            rec_id = db.save_recommendation(user_id, s.task["task_id"], s.reason, s.score,
                                            rec_date=day.isoformat(), based_on_date=day.isoformat(), path=path)
            if rng.random() < chance_of_completing(log, s.task):
                status = db.COMPLETED
                completed_today += 1
            elif s.task["difficulty"] == 3 and rng.random() < 0.5:
                status = db.TOO_HARD
            else:
                status = db.NOT_COMPLETED
            db.answer_recommendation(rec_id, status, path=path)
            total += 1

        done += completed_today
        yesterday_mood, completed_yesterday = log["mood"], completed_today

    return {"start": start, "end": end, "suggestions": total, "completed": done,
            "stressful_from": start + timedelta(days=stress_from),
            "stressful_to": start + timedelta(days=stress_to - 1)}


def main():
    parser = argparse.ArgumentParser(description="Create synthetic demo data in data/demo.db.")
    parser.add_argument("--days", type=int, default=90)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    info = create_demo(config.DEMO_DB_PATH, args.days, args.seed)
    print(f"Demo database: {config.DEMO_DB_PATH}")
    print(f"{args.days} days, {info['start']} to {info['end']}")
    print(f"{info['suggestions']} suggestions, {info['completed']} completed")
    print(f"Planted stressful period: {info['stressful_from']} to {info['stressful_to']}")
    print(f"Planted activation effect: +{ACTIVATION_EFFECT} next-day mood per completed activity")
    print("\nOpen the app on the demo data with:\n  BASS_DB_PATH=data/demo.db python main.py")


if __name__ == "__main__":
    main()
