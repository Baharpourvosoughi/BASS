"""Online demo mode: every visitor gets a private, temporary copy of the demo data."""

import os
import time

import pytest

from bass import config, db, online_demo


@pytest.fixture
def template(tmp_path_factory, monkeypatch):
    monkeypatch.delenv("BASS_MODEL_PATH", raising=False)
    monkeypatch.setattr(config, "MODELS_DIR", tmp_path_factory.mktemp("models"))
    folder = tmp_path_factory.mktemp("online_demo")
    return folder, online_demo.build_template(folder)


def test_switched_on_only_by_the_setting(monkeypatch):
    monkeypatch.delenv("BASS_ONLINE_DEMO", raising=False)
    assert not online_demo.is_on()
    for value in ("true", "True", "1", "yes"):
        monkeypatch.setenv("BASS_ONLINE_DEMO", value)
        assert online_demo.is_on()
    monkeypatch.setenv("BASS_ONLINE_DEMO", "false")
    assert not online_demo.is_on()


def test_template_has_demo_data_and_a_model(template):
    _, template_db = template
    assert len(db.get_logs(db.get_default_user_id(template_db), path=template_db)) == 90
    assert config.model_path(template_db).exists()


def test_visitors_get_separate_copies(template, check_in):
    folder, template_db = template
    first = online_demo.new_visitor_copy(template_db, folder)
    second = online_demo.new_visitor_copy(template_db, folder)
    assert first != second
    assert config.model_path(first).exists() and config.model_path(second).exists()

    user = db.get_default_user_id(first)
    db.save_daily_log(user, check_in, log_date="2030-01-01", path=first)   # one visitor checks in
    assert db.get_log(user, "2030-01-01", path=first) is not None
    assert db.get_log(user, "2030-01-01", path=second) is None              # the other sees nothing
    assert db.get_log(user, "2030-01-01", path=template_db) is None         # the template is unchanged


def test_old_copies_are_removed(template):
    folder, template_db = template
    copy = online_demo.new_visitor_copy(template_db, folder)
    long_ago = time.time() - (online_demo.VISITOR_COPY_LIFETIME_HOURS + 1) * 3600
    os.utime(copy, (long_ago, long_ago))
    online_demo.remove_old_copies(copy.parent)
    assert not copy.exists() and not config.model_path(copy).exists()
