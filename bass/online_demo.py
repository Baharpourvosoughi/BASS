"""Online demo mode, for showing BASS on a public website (Streamlit Community Cloud).

On a website, many visitors use the same running app at the same time, so they
must not share one database. In online demo mode:

- A demo database (90 days of synthetic data, see experiments/seed_demo_data.py)
  and its completion model are built once, when the app starts.
- Every visitor gets their own private copy of them. Whatever a visitor enters
  only changes their copy, so visitors never see each other's input.
- Copies are temporary: old copies are deleted, and nothing is kept for long.

The mode is switched on only by the BASS_ONLINE_DEMO setting. On Streamlit
Community Cloud it is set in the app's Secrets:   BASS_ONLINE_DEMO = "true"
When BASS runs on your own computer this setting is not there, so the app uses
your own database as usual.
"""

import os
import shutil
import sys
import tempfile
import time
import uuid
from pathlib import Path

from bass import config

# All demo files (databases, models, exports) live in the system's temporary folder,
# never in the project's data/ or models/ folders.
DEMO_DIR = Path(tempfile.gettempdir()) / "bass_online_demo"
VISITOR_COPY_LIFETIME_HOURS = 6

EXPERIMENTS_DIR = config.PROJECT_ROOT / "experiments"


def use_temporary_models_folder(folder=None):
    """Keep demo models in the temporary folder too, instead of the project's models/ folder."""
    config.MODELS_DIR = Path(folder or DEMO_DIR) / "models"


def is_on():
    """True when the BASS_ONLINE_DEMO setting is "true" (or "1" / "yes")."""
    return os.environ.get("BASS_ONLINE_DEMO", "").strip().lower() in ("1", "true", "yes")


def build_template(folder=None):
    """Create the shared demo database and train its model. Returns the template database path.

    This takes a few seconds and only needs to happen once while the app is running.
    """
    folder = Path(folder or DEMO_DIR) / "template"
    template_db = folder / "online_demo_template.db"
    if template_db.exists() and config.model_path(template_db).exists():
        return template_db

    folder.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(EXPERIMENTS_DIR))
    from seed_demo_data import create_demo   # noqa: E402  (scripts in experiments/)
    from train_model import train            # noqa: E402

    create_demo(template_db)
    train(template_db, save_to=config.model_path(template_db))
    return template_db


def new_visitor_copy(template_db, folder=None):
    """Give one visitor their own copy of the demo database and its model.

    Returns the path of the copied database. The copied model is placed where
    config.model_path() looks for it, so the rest of the app needs no changes.
    """
    folder = Path(folder or DEMO_DIR) / "visitors"
    folder.mkdir(parents=True, exist_ok=True)
    remove_old_copies(folder)

    visitor_db = folder / f"visitor_{uuid.uuid4().hex}.db"
    shutil.copy(template_db, visitor_db)
    template_model = config.model_path(template_db)
    if template_model.exists():
        visitor_model = config.model_path(visitor_db)
        visitor_model.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(template_model, visitor_model)
    return visitor_db


def remove_old_copies(folder, max_age_hours=VISITOR_COPY_LIFETIME_HOURS):
    """Delete visitor copies (and their models) that are older than max_age_hours."""
    cutoff = time.time() - max_age_hours * 3600
    for old_db in Path(folder).glob("visitor_*.db"):
        if old_db.stat().st_mtime < cutoff:
            model = config.model_path(old_db)
            old_db.unlink(missing_ok=True)
            model.unlink(missing_ok=True)


def export_folder(visitor_db):
    """Exports for a visitor go next to their copy, not into the project folder."""
    return Path(visitor_db).parent / f"{Path(visitor_db).stem}_exports"
