import sqlite3

from bass import db
from bass.task_catalog import TASKS


def test_one_check_in_per_day(user, check_in):
    db.save_daily_log(user, check_in, log_date="2026-01-01")
    db.save_daily_log(user, {**check_in, "mood": 9}, log_date="2026-01-01")
    logs = db.get_logs(user)
    assert len(logs) == 1 and logs[0]["mood"] == 9


def test_library_is_loaded(database):
    assert len(db.get_tasks()) == len(TASKS)


def test_hidden_and_custom_tasks(user):
    task_id = db.get_tasks()[0]["task_id"]
    db.set_task_hidden(task_id)
    assert task_id not in {t["task_id"] for t in db.get_tasks()}
    assert task_id in {t["task_id"] for t in db.get_tasks(include_hidden=True)}

    mine = db.add_custom_task("Call grandma", "social", 1, 1, 3, 15, "both")
    assert any(t["task_id"] == mine and t["source"] == "custom" for t in db.get_tasks())
    db.delete_custom_task(task_id)          # library tasks cannot be deleted
    db.delete_custom_task(mine)
    ids = {t["task_id"] for t in db.get_tasks(include_hidden=True)}
    assert task_id in ids and mine not in ids


def test_answers_feed_history_and_feedback(user, check_in):
    db.save_daily_log(user, check_in, log_date="2026-01-01")
    tasks = db.get_tasks()
    a = db.save_recommendation(user, tasks[0]["task_id"], "r", rec_date="2026-01-01")
    b = db.save_recommendation(user, tasks[1]["task_id"], "r", rec_date="2026-01-01")
    assert len(db.get_pending_recommendations(user)) == 2

    db.answer_recommendation(a, db.COMPLETED)
    db.answer_recommendation(b, db.TOO_HARD)
    assert db.get_pending_recommendations(user) == []
    assert db.get_task_feedback(user) == {tasks[1]["task_id"]: {"too_hard": 1, "not_relevant": 0}}
    assert db.get_daily_completed_counts(user) == {"2026-01-01": 1}
    assert len(db.get_answered_recommendations(user)) == 2


def test_same_suggestion_twice_a_day_is_stored_once(user):
    task_id = db.get_tasks()[0]["task_id"]
    assert db.save_recommendation(user, task_id, "r") == db.save_recommendation(user, task_id, "r")


def test_older_database_is_upgraded(tmp_path, monkeypatch):
    """A database from the first version of the app: duplicate check-ins and fewer columns."""
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE users (user_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, start_date TEXT NOT NULL);
        CREATE TABLE daily_logs (log_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, log_date TEXT NOT NULL,
            mood INTEGER, energy INTEGER, stress INTEGER, sleep_hours REAL, social_interaction INTEGER,
            exercise_minutes INTEGER, tasks_done INTEGER);
        CREATE TABLE tasks (task_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, category TEXT,
            difficulty INTEGER, energy_required INTEGER, social_level INTEGER);
        CREATE TABLE recommendations (recommendation_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
            task_id INTEGER, rec_date TEXT, reason TEXT);
        INSERT INTO users (name, start_date) VALUES ('u', '2026-01-01');
        INSERT INTO tasks (name, category, difficulty, energy_required, social_level) VALUES ('Old task', 'project', 1, 1, 1);
        INSERT INTO daily_logs (user_id, log_date, mood) VALUES (1, '2026-01-01', 3);
        INSERT INTO daily_logs (user_id, log_date, mood) VALUES (1, '2026-01-01', 8);
        INSERT INTO recommendations (user_id, task_id, rec_date, reason) VALUES (1, 1, '2026-01-01', 'r');
    """)
    conn.close()
    monkeypatch.setenv("BASS_DB_PATH", str(path))

    db.init_db()
    db.init_db()  # running twice must be harmless

    assert [log["mood"] for log in db.get_logs(1)] == [8]
    assert "Old task" not in {t["name"] for t in db.get_tasks(include_hidden=True)}
    assert db.get_pending_recommendations(1) == []
    assert len(db.get_tasks()) == len(TASKS)
    with db.connect() as conn:
        assert conn.execute("SELECT based_on_date FROM recommendations").fetchone()[0] == "2026-01-01"


def test_hiding_or_deleting_an_unknown_task_says_so(database):
    assert db.set_task_hidden(99999) is False
    assert db.delete_custom_task(db.get_tasks()[0]["task_id"]) is False   # a library task
