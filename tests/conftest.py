"""Shared test setup: every test gets its own empty database and no model."""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))


@pytest.fixture
def database(tmp_path, monkeypatch):
    path = tmp_path / "test.db"
    monkeypatch.setenv("BASS_DB_PATH", str(path))
    monkeypatch.setenv("BASS_MODEL_PATH", str(tmp_path / "model.joblib"))
    from bass import db
    db.init_db()
    return path


@pytest.fixture
def user(database):
    from bass import db
    return db.get_default_user_id()


@pytest.fixture
def check_in():
    """An ordinary, middle-of-the-road day."""
    return {"mood": 5, "energy": 5, "stress": 5, "sleep_hours": 7.0,
            "social_interaction": 3, "exercise_minutes": 30}
