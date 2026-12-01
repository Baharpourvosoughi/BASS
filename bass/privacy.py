"""The user's control over their own data.

- Export: copy all of your data to CSV files you can open in Excel.
- Export for a study: a coded copy for a pilot study (no names, no dates,
  no custom task text), identified only by a participant code. It is "coded"
  rather than fully anonymous, because the researcher keeps a separate list
  linking codes to names until the pilot ends.
- Delete: remove all check-ins, suggestions and custom tasks from this computer.

Nothing is ever sent over the internet by the app.
"""

import csv
from datetime import date, datetime
from pathlib import Path

from bass import config, db


def _write_csv(path, rows, columns):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def export_my_data(user_id, folder=None, path=None):
    """Write check-ins, suggestions and custom tasks to CSV files. Returns the list of files."""
    folder = Path(folder or config.EXPORT_DIR) / f"my_data_{datetime.now():%Y%m%d_%H%M%S}"
    folder.mkdir(parents=True, exist_ok=True)

    logs = db.get_logs(user_id, path=path)
    with db.connect(path) as conn:
        suggestions = [dict(r) for r in conn.execute("""
            SELECT r.rec_date AS date, t.name AS task, t.category, r.reason, r.status
            FROM recommendations r JOIN tasks t ON r.task_id = t.task_id
            WHERE r.user_id = ? ORDER BY r.rec_date""", (user_id,))]
    custom = [t for t in db.get_tasks(include_hidden=True, path=path) if t["source"] == "custom"]

    files = [folder / "check_ins.csv", folder / "suggestions.csv", folder / "my_tasks.csv"]
    _write_csv(files[0], logs, ["log_date", *db.LOG_FIELDS])
    _write_csv(files[1], suggestions, ["date", "task", "category", "reason", "status"])
    _write_csv(files[2], custom, ["name", "category", "difficulty", "energy_required", "social_level",
                                  "duration_min", "activity_type", "is_hidden"])
    return files


def export_for_study(user_id, participant_code, folder=None, path=None):
    """Coded export for a pilot study.

    Dates become day numbers (day 0 = first check-in), custom task names are
    removed (only their category and ratings are kept), and the file is named
    with the participant code only.
    """
    code = "".join(ch for ch in participant_code.upper() if ch.isalnum())
    if not code:
        raise ValueError("Please enter a participant code, for example P07.")
    folder = Path(folder or config.EXPORT_DIR)
    folder.mkdir(parents=True, exist_ok=True)

    logs = db.get_logs(user_id, path=path)
    if not logs:
        raise ValueError("There are no check-ins to export yet.")
    first_day = date.fromisoformat(logs[0]["log_date"])

    def day_number(iso_date):
        return (date.fromisoformat(iso_date) - first_day).days

    check_ins = [{"participant": code, "day": day_number(l["log_date"]),
                  **{f: l[f] for f in db.LOG_FIELDS}} for l in logs]
    suggestions = [{"participant": code, "day": day_number(r["rec_date"]), "category": r["category"],
                    "difficulty": r["difficulty"], "energy_required": r["energy_required"],
                    "social_level": r["social_level"], "custom_task": int(r["source"] == "custom"),
                    "status": r["status"], "mood": r["mood"], "energy": r["energy"], "stress": r["stress"]}
                   for r in db.get_answered_recommendations(user_id, path=path)]

    files = [folder / f"study_{code}_checkins.csv", folder / f"study_{code}_suggestions.csv"]
    _write_csv(files[0], check_ins, ["participant", "day", *db.LOG_FIELDS])
    _write_csv(files[1], suggestions, ["participant", "day", "category", "difficulty", "energy_required",
                                       "social_level", "custom_task", "status", "mood", "energy", "stress"])
    return files


def delete_all_my_data(user_id, path=None):
    """Remove every check-in, suggestion and custom task, and un-hide library tasks."""
    with db.connect(path) as conn:
        conn.execute("DELETE FROM daily_logs WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM recommendations WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM tasks WHERE source = 'custom'")
        conn.execute("UPDATE tasks SET is_hidden = 0")
        # Tables from older versions of the app may also hold personal data.
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "task_history" in tables:
            conn.execute("DELETE FROM task_history WHERE user_id = ?", (user_id,))
    model = config.model_path(path)
    if model.exists():
        model.unlink()  # this database's model was learned from this data, so it goes too
