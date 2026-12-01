"""Local SQLite storage.

All data stays on the user's own computer, in one file (data/app.db by default).

Tables
------
users            one row per person using this copy of the app
daily_logs       one check-in per person per day (a second check-in on the
                 same day replaces the first)
tasks            the built-in library plus any tasks the user added
recommendations  every suggestion that was shown, and what happened to it.
                 `based_on_date` is the date of the check-in the suggestion was
                 made from (usually the same day as `rec_date`).

Recommendation status
---------------------
pending        shown, no answer yet
completed      the user did it
not_completed  the user did not do it
too_hard       not done, and the user said it was too hard
not_relevant   not done, and the user said it does not fit them
unknown        shown before answers were recorded (older databases)
"""

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta

from bass import config
from bass.task_catalog import TASKS

# Check-in fields, in the order they are asked.
LOG_FIELDS = ["mood", "energy", "stress", "sleep_hours", "social_interaction", "exercise_minutes"]

PENDING = "pending"
COMPLETED = "completed"
NOT_COMPLETED = "not_completed"
TOO_HARD = "too_hard"
NOT_RELEVANT = "not_relevant"
ANSWERED = (COMPLETED, NOT_COMPLETED, TOO_HARD, NOT_RELEVANT)

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        user_id     INTEGER PRIMARY KEY AUTOINCREMENT,
        name        TEXT NOT NULL,
        start_date  TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS daily_logs (
        log_id              INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id             INTEGER NOT NULL,
        log_date            TEXT NOT NULL,
        mood                INTEGER,
        energy              INTEGER,
        stress              INTEGER,
        sleep_hours         REAL,
        social_interaction  INTEGER,
        exercise_minutes    INTEGER,
        updated_at          TEXT
    )""",
    """CREATE TABLE IF NOT EXISTS tasks (
        task_id          INTEGER PRIMARY KEY AUTOINCREMENT,
        name             TEXT NOT NULL,
        category         TEXT,
        difficulty       INTEGER,
        energy_required  INTEGER,
        social_level     INTEGER,
        duration_min     INTEGER,
        activity_type    TEXT,
        source           TEXT DEFAULT 'catalog',
        is_hidden        INTEGER DEFAULT 0
    )""",
    """CREATE TABLE IF NOT EXISTS recommendations (
        recommendation_id  INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id            INTEGER,
        task_id            INTEGER,
        rec_date           TEXT,
        reason             TEXT,
        score              REAL,
        predicted_prob     REAL,
        status             TEXT,
        answered_at        TEXT,
        based_on_date      TEXT
    )""",
]

# Columns that may be missing in databases created by older versions of the app.
COLUMNS_TO_ADD = {
    "daily_logs": {"updated_at": "TEXT"},
    "tasks": {"duration_min": "INTEGER", "activity_type": "TEXT",
              "source": "TEXT DEFAULT 'catalog'", "is_hidden": "INTEGER DEFAULT 0"},
    "recommendations": {"score": "REAL", "predicted_prob": "REAL", "status": "TEXT", "answered_at": "TEXT",
                        "based_on_date": "TEXT"},
}


# ---------------------------------------------------------------------------
# Connection
# ---------------------------------------------------------------------------

@contextmanager
def connect(path=None):
    """Open the database, commit if everything worked, and always close it.

    Rows can be read like dictionaries: row["mood"].
    """
    path = path or config.db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def today_str():
    return date.today().isoformat()


def days_before(day, n):
    """The date `n` days before `day` (a date object), as text."""
    return (day - timedelta(days=n)).isoformat()


# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

def init_db(path=None):
    """Create the tables, upgrade older databases, and load the task library."""
    with connect(path) as conn:
        for statement in SCHEMA:
            conn.execute(statement)
        _upgrade_old_database(conn)
        _sync_task_library(conn)
        if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            conn.execute("INSERT INTO users (name, start_date) VALUES (?, ?)", ("DefaultUser", today_str()))


def _upgrade_old_database(conn):
    """Bring a database from an older version of the app up to date. Safe to run every time."""
    for table, columns in COLUMNS_TO_ADD.items():
        existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
        for column, definition in columns.items():
            if column not in existing:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")

    # Keep only the latest check-in per day, then enforce one per day from now on.
    conn.execute("""
        DELETE FROM daily_logs
        WHERE log_id NOT IN (SELECT MAX(log_id) FROM daily_logs GROUP BY user_id, log_date)
    """)
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_log_per_day ON daily_logs (user_id, log_date)")

    # Suggestions saved before answers were recorded have no known outcome.
    conn.execute("UPDATE recommendations SET status = 'unknown' WHERE status IS NULL")
    # Older suggestions did not store the check-in date; assume the same day.
    conn.execute("UPDATE recommendations SET based_on_date = rec_date WHERE based_on_date IS NULL")


def _sync_task_library(conn):
    """Make the tasks table match task_catalog.py.

    Library tasks are matched by name. A library task that is no longer in the
    catalog is marked 'retired': it is never suggested again, but old
    recommendations that point to it still work.
    """
    catalog_names = set()
    for name, category, difficulty, energy, social, duration, activity_type in TASKS:
        catalog_names.add(name)
        values = (category, difficulty, energy, social, duration, activity_type)
        row = conn.execute("SELECT task_id FROM tasks WHERE name = ? AND source != 'custom'", (name,)).fetchone()
        if row:
            conn.execute("""
                UPDATE tasks SET category = ?, difficulty = ?, energy_required = ?, social_level = ?,
                                 duration_min = ?, activity_type = ?, source = 'catalog'
                WHERE task_id = ?""", values + (row["task_id"],))
        else:
            conn.execute("""
                INSERT INTO tasks (name, category, difficulty, energy_required, social_level,
                                   duration_min, activity_type, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'catalog')""", (name,) + values)

    for row in conn.execute("SELECT task_id, name FROM tasks WHERE source = 'catalog'").fetchall():
        if row["name"] not in catalog_names:
            conn.execute("UPDATE tasks SET source = 'retired' WHERE task_id = ?", (row["task_id"],))


# ---------------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------------

def get_default_user_id(path=None):
    """This app is used by one person per computer, so the first user is the user."""
    with connect(path) as conn:
        row = conn.execute("SELECT user_id FROM users ORDER BY user_id LIMIT 1").fetchone()
    return row[0] if row else None


def create_user(name, path=None):
    with connect(path) as conn:
        return conn.execute("INSERT INTO users (name, start_date) VALUES (?, ?)", (name, today_str())).lastrowid


# ---------------------------------------------------------------------------
# Daily check-ins
# ---------------------------------------------------------------------------

def save_daily_log(user_id, values, log_date=None, path=None):
    """Save a check-in. `values` is a dict with every name in LOG_FIELDS.

    If there is already a check-in for that day, it is replaced.
    """
    log_date = log_date or today_str()
    columns = ", ".join(LOG_FIELDS)
    placeholders = ", ".join("?" for _ in LOG_FIELDS)
    updates = ", ".join(f"{field} = excluded.{field}" for field in LOG_FIELDS)
    with connect(path) as conn:
        conn.execute(f"""
            INSERT INTO daily_logs (user_id, log_date, {columns}, updated_at)
            VALUES (?, ?, {placeholders}, ?)
            ON CONFLICT (user_id, log_date) DO UPDATE SET {updates}, updated_at = excluded.updated_at
        """, [user_id, log_date] + [values[f] for f in LOG_FIELDS] + [datetime.now().isoformat()])


def get_log(user_id, log_date=None, path=None):
    """The check-in for one day (today by default), or None."""
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM daily_logs WHERE user_id = ? AND log_date = ?",
                           (user_id, log_date or today_str())).fetchone()
    return dict(row) if row else None


def get_latest_log(user_id, path=None):
    with connect(path) as conn:
        row = conn.execute("SELECT * FROM daily_logs WHERE user_id = ? ORDER BY log_date DESC LIMIT 1",
                           (user_id,)).fetchone()
    return dict(row) if row else None


def get_logs(user_id, path=None):
    """All check-ins for a user, oldest first."""
    with connect(path) as conn:
        rows = conn.execute("SELECT * FROM daily_logs WHERE user_id = ? ORDER BY log_date", (user_id,)).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------

TASK_COLUMNS = ("task_id, name, category, difficulty, energy_required, social_level, "
                "duration_min, activity_type, source, is_hidden")


def get_tasks(include_hidden=False, path=None):
    """Tasks that can be suggested (library + custom), optionally including hidden ones."""
    hidden_filter = "" if include_hidden else "AND is_hidden = 0"
    with connect(path) as conn:
        rows = conn.execute(f"""
            SELECT {TASK_COLUMNS} FROM tasks
            WHERE source != 'retired' {hidden_filter}
            ORDER BY category, difficulty, task_id""").fetchall()
    return [dict(r) for r in rows]


def add_custom_task(name, category, difficulty, energy_required, social_level,
                    duration_min, activity_type, path=None):
    """Add a task written by the user. Returns its new id."""
    with connect(path) as conn:
        cur = conn.execute("""
            INSERT INTO tasks (name, category, difficulty, energy_required, social_level,
                               duration_min, activity_type, source)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'custom')""",
            (name.strip(), category, difficulty, energy_required, social_level, duration_min, activity_type))
        return cur.lastrowid


def set_task_hidden(task_id, hidden=True, path=None):
    """Hidden tasks are never suggested; they can be shown again at any time.

    Returns True if a task with this id exists.
    """
    with connect(path) as conn:
        cur = conn.execute("UPDATE tasks SET is_hidden = ? WHERE task_id = ? AND source != 'retired'",
                           (int(hidden), task_id))
        return cur.rowcount > 0


def delete_custom_task(task_id, path=None):
    """Delete a task the user added. Library tasks can only be hidden.

    Returns True if a task was deleted.
    """
    with connect(path) as conn:
        cur = conn.execute("DELETE FROM tasks WHERE task_id = ? AND source = 'custom'", (task_id,))
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Recommendations and answers
# ---------------------------------------------------------------------------

def save_recommendation(user_id, task_id, reason, score=None, predicted_prob=None, rec_date=None,
                        based_on_date=None, path=None):
    """Store a suggestion that was shown. Showing the same task twice on one day keeps one record.

    `based_on_date` is the date of the check-in the suggestion was made from
    (the same day as `rec_date` unless given).
    """
    rec_date = rec_date or today_str()
    based_on_date = based_on_date or rec_date
    with connect(path) as conn:
        existing = conn.execute("""
            SELECT recommendation_id FROM recommendations
            WHERE user_id = ? AND task_id = ? AND rec_date = ? AND status = ?""",
            (user_id, task_id, rec_date, PENDING)).fetchone()
        if existing:
            return existing[0]
        cur = conn.execute("""
            INSERT INTO recommendations (user_id, task_id, rec_date, reason, score, predicted_prob, status,
                                         based_on_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (user_id, task_id, rec_date, reason, score, predicted_prob, PENDING, based_on_date))
        return cur.lastrowid


def get_suggestions_made_on(user_id, day=None, path=None):
    """The suggestions made on one day (today by default), in the order they were made.

    Each is a dict with "task_id" and "reason".
    """
    with connect(path) as conn:
        rows = conn.execute("""
            SELECT task_id, reason FROM recommendations WHERE user_id = ? AND rec_date = ?
            ORDER BY recommendation_id""", (user_id, day or today_str())).fetchall()
    return [dict(r) for r in rows]


def get_pending_recommendations(user_id, path=None):
    """Suggestions that are still waiting for an answer, oldest first."""
    with connect(path) as conn:
        rows = conn.execute("""
            SELECT r.recommendation_id, r.rec_date, r.reason, t.task_id, t.name, t.category
            FROM recommendations r JOIN tasks t ON r.task_id = t.task_id
            WHERE r.user_id = ? AND r.status = ?
            ORDER BY r.rec_date, r.recommendation_id""", (user_id, PENDING)).fetchall()
    return [dict(r) for r in rows]


def answer_recommendation(recommendation_id, status, path=None):
    """Record what happened to a suggestion. `status` must be one of ANSWERED."""
    if status not in ANSWERED:
        raise ValueError(f"Unknown status: {status}")
    with connect(path) as conn:
        conn.execute("UPDATE recommendations SET status = ?, answered_at = ? WHERE recommendation_id = ?",
                     (status, datetime.now().isoformat(), recommendation_id))


def get_recently_completed_task_ids(user_id, today=None, path=None):
    """Tasks completed in the last few days; these are not suggested again yet."""
    today = today or date.today()
    with connect(path) as conn:
        rows = conn.execute("""
            SELECT DISTINCT task_id FROM recommendations
            WHERE user_id = ? AND status = ? AND rec_date >= ?""",
            (user_id, COMPLETED, days_before(today, config.RECENTLY_DONE_DAYS))).fetchall()
    return {r[0] for r in rows}


def get_recent_categories(user_id, today=None, path=None):
    """Categories suggested during the past week (today not included)."""
    today = today or date.today()
    with connect(path) as conn:
        rows = conn.execute("""
            SELECT DISTINCT t.category FROM recommendations r JOIN tasks t ON r.task_id = t.task_id
            WHERE r.user_id = ? AND r.rec_date >= ? AND r.rec_date < ?""",
            (user_id, days_before(today, config.VARIETY_WINDOW_DAYS), today.isoformat())).fetchall()
    return {r[0] for r in rows}


def get_category_history(user_id, path=None):
    """For each category: (number completed, number answered)."""
    with connect(path) as conn:
        rows = conn.execute(f"""
            SELECT t.category, SUM(r.status = ?), COUNT(*)
            FROM recommendations r JOIN tasks t ON r.task_id = t.task_id
            WHERE r.user_id = ? AND r.status IN ({",".join("?" * len(ANSWERED))})
            GROUP BY t.category""", (COMPLETED, user_id, *ANSWERED)).fetchall()
    return {r[0]: (int(r[1]), int(r[2])) for r in rows}


def get_task_feedback(user_id, path=None):
    """For each task: how often the user said it was too hard or not relevant."""
    with connect(path) as conn:
        rows = conn.execute("""
            SELECT task_id, SUM(status = ?), SUM(status = ?) FROM recommendations
            WHERE user_id = ? AND status IN (?, ?) GROUP BY task_id""",
            (TOO_HARD, NOT_RELEVANT, user_id, TOO_HARD, NOT_RELEVANT)).fetchall()
    return {r[0]: {"too_hard": int(r[1]), "not_relevant": int(r[2])} for r in rows}


def get_daily_completed_counts(user_id, path=None):
    """{date: number of suggestions completed} for every day that has at least one answer."""
    with connect(path) as conn:
        rows = conn.execute(f"""
            SELECT rec_date, SUM(status = ?) FROM recommendations
            WHERE user_id = ? AND status IN ({",".join("?" * len(ANSWERED))})
            GROUP BY rec_date""", (COMPLETED, user_id, *ANSWERED)).fetchall()
    return {r[0]: int(r[1]) for r in rows}


def get_answered_recommendations(user_id=None, path=None):
    """Every answered suggestion joined with the check-in it was based on and the task's attributes.

    Used to train the completion model and to export data for a study.
    """
    user_filter = "AND r.user_id = ?" if user_id is not None else ""
    params = [*ANSWERED] + ([user_id] if user_id is not None else [])
    with connect(path) as conn:
        rows = conn.execute(f"""
            SELECT r.user_id, r.rec_date, r.status, t.category, t.difficulty, t.energy_required,
                   t.social_level, t.source, l.mood, l.energy, l.stress
            FROM recommendations r
            JOIN tasks t ON r.task_id = t.task_id
            JOIN daily_logs l ON l.user_id = r.user_id AND l.log_date = COALESCE(r.based_on_date, r.rec_date)
            WHERE r.status IN ({",".join("?" * len(ANSWERED))}) {user_filter}
            ORDER BY r.rec_date""", params).fetchall()
    return [dict(r) for r in rows]
