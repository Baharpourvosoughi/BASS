"""Settings used across BASS.

Every number that shapes the app's behaviour lives here, so it is easy to find,
explain and change. File paths are built from the project folder, so the app
finds its data no matter which folder it is started from.
"""

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
MODELS_DIR = PROJECT_ROOT / "models"
EXPORT_DIR = PROJECT_ROOT / "exports"

# A separate database for synthetic demo data, so it never mixes with real data.
DEMO_DB_PATH = DATA_DIR / "demo.db"


def db_path() -> Path:
    """The database the app uses.

    Set the BASS_DB_PATH environment variable to use a different file,
    for example the demo database:  BASS_DB_PATH=data/demo.db python main.py
    """
    return Path(os.environ.get("BASS_DB_PATH", DATA_DIR / "app.db"))


def model_path(database=None) -> Path:
    """Where the optional completion model for a database is saved and loaded.

    Each database has its own model file, named after the database
    (data/demo.db -> models/demo_completion_model.joblib), so a model trained
    on demo data is never used for real data.
    Set BASS_MODEL_PATH to use a specific file instead.
    """
    if "BASS_MODEL_PATH" in os.environ:
        return Path(os.environ["BASS_MODEL_PATH"])
    database = Path(database or db_path())
    return MODELS_DIR / f"{database.stem}_completion_model.joblib"


# ---------------------------------------------------------------------------
# Recommendations
# ---------------------------------------------------------------------------

SUGGESTIONS_PER_DAY = 3

# A task completed within this many days is not suggested again.
RECENTLY_DONE_DAYS = 3

# Personal preference: how often this person completes tasks in a category.
# The rate starts at 50% (as if 2 out of 4 were done) and moves as real
# answers come in, so a single answer cannot swing it too far.
PREFERENCE_WEIGHT = 4.0
PRIOR_DONE = 2
PRIOR_TRIED = 4

# The optional model's predicted probability (0 to 1) is multiplied by this.
MODEL_WEIGHT = 3.0

# Small bonus for categories that were not suggested in the past week.
VARIETY_BONUS = 1.0
VARIETY_WINDOW_DAYS = 7

# Penalties from the person's feedback on a specific task.
TOO_HARD_PENALTY = 1.0
NOT_RELEVANT_PENALTY = 2.0
MAX_FEEDBACK_PENALTY = 4.0

# The features the completion model uses, in this exact order.
MODEL_FEATURES = ["mood", "energy", "stress", "difficulty", "energy_required", "social_level"]

# ---------------------------------------------------------------------------
# Mood over time
# ---------------------------------------------------------------------------

ROLLING_WINDOW_DAYS = 7      # window for the moving average
COMPARISON_PERIOD_DAYS = 14  # "last two weeks" vs "the two weeks before"
MIN_DAYS_FOR_TRENDS = 10     # fewer check-ins than this: show a message instead
MIN_PAIRS_FOR_CORRELATION = 14
MEANINGFUL_CORRELATION = 0.3  # smaller correlations are not reported as findings

# Weekly rhythm (cosinor): a 7-day wave fitted to daily mood.
MIN_DAYS_FOR_RHYTHM = 14      # at least two weeks of check-ins
MEANINGFUL_WEEKLY_SWING = 1.0  # best and worst weekday of the wave must differ by this much to be reported

# Bouncing back (recovery time) after a dip.
DIP_BELOW_AVERAGE = 1.0       # a dip is a day at least this many points below the person's own average
MIN_DIPS_FOR_RECOVERY = 3     # fewer finished dips than this: too few to describe a usual recovery time

# ---------------------------------------------------------------------------
# Safety
# ---------------------------------------------------------------------------

LOW_MOOD_THRESHOLD = 4       # mood at or below this counts as a low-mood day
LOW_MOOD_STREAK_DAYS = 3     # this many low-mood days in a row shows support resources

SUPPORT_RESOURCES = [
    "If you are in danger or thinking about harming yourself, call your local emergency number now.",
    "Canada: call or text 988 (Suicide Crisis Helpline), available 24/7.",
    "Iran: call 123 (Social Emergency, 24/7) or 1480 (national counselling line).",
    "Talking to someone you trust, or to a doctor or counsellor, can also help.",
]
