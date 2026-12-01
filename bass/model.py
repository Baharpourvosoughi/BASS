"""The optional completion model.

The model estimates how likely a person is to complete a task, from the day's
mood, energy and stress and the task's difficulty, energy and social demand.
It is trained by experiments/train_model.py and saved as a file. Each database
has its own model file (see config.model_path).

The app works fine without it. The model is only used when the file exists,
loads correctly, uses the expected features, and was trained on both outcomes
(completed and not completed). Otherwise the app explains why it is skipped.
"""

import warnings

from bass import config


def load_model(path=None):
    """Return (model or None, short status message for the user).

    By default this is the model for the database the app is using.
    """
    path = path or config.model_path()
    if not path.exists():
        return None, "no trained model yet"

    try:
        import joblib
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            saved = joblib.load(path)
    except Exception:
        return None, "the model file could not be read"

    if not isinstance(saved, dict) or "model" not in saved:
        return None, "the model file has an unexpected format"
    if saved.get("features") != config.MODEL_FEATURES:
        return None, "the model was trained on different features"

    model = saved["model"]
    if sorted(getattr(model, "classes_", [])) != [0, 1]:
        return None, "the model has not seen both outcomes yet"
    return model, "model loaded"


def predict_probabilities(model, log, tasks):
    """Probability of completion for each task, as {task_id: probability}.

    All tasks are predicted in one call, which is much faster than one call per task.
    """
    if model is None or not tasks:
        return None
    rows = [[log["mood"], log["energy"], log["stress"],
             t["difficulty"], t["energy_required"], t["social_level"]] for t in tasks]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        probs = model.predict_proba(rows)[:, list(model.classes_).index(1)]
    return {t["task_id"]: float(p) for t, p in zip(tasks, probs)}
