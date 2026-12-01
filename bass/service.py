"""Glue between the database and the recommender.

Both interfaces (terminal and web dashboard) call these functions, so the
steps for producing suggestions are written in exactly one place.
"""

from datetime import date

from bass import config, db
from bass.model import load_model, predict_probabilities
from bass.recommender import Context, score_task, suggest


def build_context(user_id, today=None, path=None):
    """Collect everything the recommender needs to know about this person's history."""
    today = today or date.today()
    return Context(
        recently_done=db.get_recently_completed_task_ids(user_id, today, path=path),
        recent_categories=db.get_recent_categories(user_id, today, path=path),
        category_history=db.get_category_history(user_id, path=path),
        feedback=db.get_task_feedback(user_id, path=path),
    )


def todays_suggestions(user_id, path=None):
    """Today's three suggestions, made from the latest check-in.

    Suggestions are made once per day and saved as pending. Opening the page
    again later the same day shows the same list with the same reasons, so
    answering one suggestion does not make new ones appear.

    Each suggestion also stores the date of the check-in it was based on. That
    is usually today, but it can be an earlier day if there is no check-in yet
    today. The model and the study export use this date to find the right check-in.

    Returns (suggestions, check-in used, model status message), or ([], None, message)
    when there is no check-in yet.
    """
    log = db.get_log(user_id, path=path) or db.get_latest_log(user_id, path=path)
    if log is None:
        return [], None, "no check-in yet"

    tasks = db.get_tasks(include_hidden=True, path=path)
    context = build_context(user_id, path=path)
    model, model_status = load_model(config.model_path(path) if path else None)
    context.probabilities = predict_probabilities(model, log, tasks)

    already_made = db.get_suggestions_made_on(user_id, path=path)
    if already_made:
        by_id = {t["task_id"]: t for t in tasks}
        made = []
        for row in already_made:
            if row["task_id"] in by_id:
                s = score_task(by_id[row["task_id"]], log, context)
                s.reason = row["reason"]  # show the reason that was given this morning
                made.append(s)
        return made, log, model_status

    tasks = [t for t in tasks if not t["is_hidden"]]
    suggestions = suggest(tasks, log, context, seed=f"{user_id}-{date.today().isoformat()}")
    for s in suggestions:
        db.save_recommendation(user_id, s.task["task_id"], s.reason, score=s.score,
                               predicted_prob=s.predicted_prob, based_on_date=log["log_date"], path=path)
    return suggestions, log, model_status
