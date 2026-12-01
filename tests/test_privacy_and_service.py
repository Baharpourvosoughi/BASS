import csv
from datetime import date, timedelta
from pathlib import Path

import pytest

from bass import db, privacy, service


def test_suggestions_need_a_check_in(user):
    suggestions, log, _ = service.todays_suggestions(user)
    assert suggestions == [] and log is None


def test_suggestions_are_saved_as_pending(user, check_in):
    db.save_daily_log(user, check_in)
    suggestions, log, status = service.todays_suggestions(user)
    assert len(suggestions) == 3 and status == "no trained model yet"
    assert len(db.get_pending_recommendations(user)) == 3


def test_same_list_all_day_even_after_answering(user, check_in):
    db.save_daily_log(user, check_in)
    first, _, _ = service.todays_suggestions(user)
    pending = db.get_pending_recommendations(user)
    db.answer_recommendation(pending[0]["recommendation_id"], db.COMPLETED)
    again, _, _ = service.todays_suggestions(user)
    assert [s.task["task_id"] for s in first] == [s.task["task_id"] for s in again]
    assert len(db.get_pending_recommendations(user)) == 2


def test_study_export_has_no_dates_or_custom_text(user, check_in, tmp_path):
    db.save_daily_log(user, check_in, log_date="2026-03-01")
    db.save_daily_log(user, check_in, log_date="2026-03-03")
    secret = db.add_custom_task("Visit my secret garden", "nature", 1, 1, 1, 10, "pleasure")
    rec = db.save_recommendation(user, secret, "r", rec_date="2026-03-03")
    db.answer_recommendation(rec, db.COMPLETED)

    files = privacy.export_for_study(user, "p-07", folder=tmp_path)
    text = "".join(f.read_text() for f in files)
    assert "2026" not in text and "secret" not in text
    rows = list(csv.DictReader(open(files[1])))
    assert rows[0]["participant"] == "P07" and rows[0]["day"] == "2" and rows[0]["custom_task"] == "1"


def test_study_export_needs_a_code(user, check_in, tmp_path):
    db.save_daily_log(user, check_in)
    with pytest.raises(ValueError):
        privacy.export_for_study(user, "  ", folder=tmp_path)


def test_export_and_delete(user, check_in, tmp_path):
    db.save_daily_log(user, check_in)
    db.add_custom_task("Mine", "values", 1, 1, 1, 5, "both")
    db.set_task_hidden(db.get_tasks()[0]["task_id"])
    files = privacy.export_my_data(user, folder=tmp_path)
    assert all(f.exists() for f in files)

    privacy.delete_all_my_data(user)
    assert db.get_logs(user) == []
    assert all(t["source"] != "custom" and not t["is_hidden"] for t in db.get_tasks(include_hidden=True))


def test_suggestions_from_yesterdays_check_in_are_kept_for_the_study(user, check_in):
    """No check-in yet today: suggestions use yesterday's check-in and must stay linked to it."""
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    db.save_daily_log(user, check_in, log_date=yesterday)
    service.todays_suggestions(user)
    for p in db.get_pending_recommendations(user):
        db.answer_recommendation(p["recommendation_id"], db.COMPLETED)
    rows = db.get_answered_recommendations(user)
    assert len(rows) == 3 and all(r["mood"] == check_in["mood"] for r in rows)


def test_reason_stays_the_same_all_day(user, check_in):
    db.save_daily_log(user, check_in)
    first, _, _ = service.todays_suggestions(user)
    db.save_daily_log(user, {**check_in, "energy": 2, "stress": 9})   # a very different check-in later
    again, _, _ = service.todays_suggestions(user)
    assert [s.reason for s in first] == [s.reason for s in again]


def test_each_database_has_its_own_model_file(monkeypatch):
    from bass import config
    monkeypatch.delenv("BASS_MODEL_PATH", raising=False)
    demo = config.model_path(Path("data/demo.db"))
    real = config.model_path(Path("data/app.db"))
    assert demo != real and demo.name == "demo_completion_model.joblib"
