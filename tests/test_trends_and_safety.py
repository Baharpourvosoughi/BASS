from datetime import date, timedelta

import pytest

from bass import config, safety, trends


def make_logs(moods, start=date(2026, 1, 5)):
    """Check-ins with the given moods on consecutive days (None = no check-in that day)."""
    logs = []
    for i, mood in enumerate(moods):
        if mood is not None:
            logs.append({"log_date": (start + timedelta(days=i)).isoformat(), "mood": mood, "energy": mood,
                         "stress": 10 - mood, "sleep_hours": 7.0, "social_interaction": 3, "exercise_minutes": 20})
    return logs


def test_too_few_check_ins_gives_no_analysis():
    assert trends.analyse(make_logs([5] * (config.MIN_DAYS_FOR_TRENDS - 1))) is None


def test_trend_of_a_steady_rise():
    result = trends.analyse(make_logs([3 + i * 0.1 for i in range(30)]))
    assert result["trend"]["direction"] == "improving"
    assert result["trend"]["slope_per_week"] == pytest.approx(0.7)


def test_missing_days_stay_as_gaps():
    table = trends.build_daily_table(make_logs([5, None, None, 6]))
    assert len(table) == 4 and table["mood"].isna().sum() == 2


def test_period_comparison():
    result = trends.analyse(make_logs([4] * 14 + [7] * 14))
    assert result["periods"]["difference"] == pytest.approx(3)


def test_correlation_sign():
    result = trends.analyse(make_logs([3, 7, 4, 8, 5, 9, 2, 6, 7, 3, 8, 4, 6, 5, 9]))
    stress = next(c for c in result["correlations"] if c["factor"] == "stress")
    assert stress["r"] == pytest.approx(-1.0) and stress["meaningful"]


def test_next_day_mood_after_active_days():
    moods = [5, 7] * 10
    logs = make_logs(moods)
    # An activity was completed on days 0, 2, 4, ... and each following day had higher mood.
    completed = {log["log_date"]: (1 if i % 2 == 0 else 0) for i, log in enumerate(logs)}
    a = trends.analyse(logs, completed)["activity"]
    assert a["after_active"] == 7 and a["after_inactive"] == 5
    # ...but the active days themselves had lower mood, and the result shows that too.
    assert a["on_active"] == 5 and a["on_inactive"] == 7


def test_summary_warns_when_active_days_were_already_better():
    """Ten good, active days, then ten low, inactive days: next-day mood is higher after
    active days, but only because those days were already better."""
    logs = make_logs([8] * 10 + [4] * 10)
    completed = {log["log_date"]: (1 if i < 10 else 0) for i, log in enumerate(logs)}
    result = trends.analyse(logs, completed)
    assert result["activity"]["on_active"] == 8 and result["activity"]["on_inactive"] == 4
    assert any("already higher" in s for s in trends.plain_summary(result))


def test_summary_sentences_are_text():
    result = trends.analyse(make_logs([5, 6, 4, 7, 5, 6, 5, 4, 6, 7, 5, 6]))
    assert all(isinstance(s, str) for s in trends.plain_summary(result))


def test_low_mood_streak():
    today = date(2026, 1, 10)
    logs = make_logs([6, 6, 6, 6, 6, 6, 6, 3, 2, 4], start=date(2026, 1, 1))
    assert safety.low_mood_streak(logs, today) == 3
    assert safety.support_message(logs, today) is not None


def test_streak_counts_from_yesterday_if_today_is_missing():
    logs = make_logs([6, 3, 3, 3], start=date(2026, 1, 1))
    assert safety.low_mood_streak(logs, date(2026, 1, 5)) == 3


def test_no_message_on_ordinary_days():
    logs = make_logs([6, 3, 6, 3, 6], start=date(2026, 1, 1))
    assert safety.support_message(logs, date(2026, 1, 5)) is None


# ---------------------------------------------------------------------------
# Weekly rhythm (cosinor) and bouncing back (recovery time)
# ---------------------------------------------------------------------------

def test_weekly_rhythm_finds_the_best_day():
    """Four weeks starting on a Monday: Sundays are 9, every other day is 5."""
    moods = [9 if i % 7 == 6 else 5 for i in range(28)]
    rhythm = trends.weekly_rhythm(trends.build_daily_table(make_logs(moods))["mood"])
    assert rhythm["peak_day"] == "Sun" and rhythm["clear"]
    assert rhythm["swing"] > config.MEANINGFUL_WEEKLY_SWING


def test_no_rhythm_in_flat_mood():
    rhythm = trends.weekly_rhythm(trends.build_daily_table(make_logs([6] * 21))["mood"])
    assert rhythm["swing"] == pytest.approx(0) and not rhythm["clear"]


def test_weekly_rhythm_needs_two_weeks():
    short = trends.build_daily_table(make_logs([5, 6] * 6))["mood"]   # 12 days
    assert trends.weekly_rhythm(short) is None


def test_recovery_times_of_known_dips():
    """Mostly 7s (average about 6.5) with three dips that last 1, 2 and 3 days."""
    moods = [7] * 30
    moods[5] = 3                        # back to 7 the next day      -> 1
    moods[10:12] = [3, 4]               # back to 7 two days later    -> 2
    moods[20:23] = [2, 2, 2]            # back to 7 three days later  -> 3
    recovery = trends.recovery_times(trends.build_daily_table(make_logs(moods))["mood"])
    assert recovery["recoveries"] == [1, 2, 3]
    assert recovery["usual_days"] == 2 and recovery["longest_days"] == 3 and recovery["enough"]


def test_a_missing_day_inside_a_dip_is_left_out():
    moods = [7] * 20
    moods[5:8] = [3, None, 7]           # we do not know when this dip ended
    recovery = trends.recovery_times(trends.build_daily_table(make_logs(moods))["mood"])
    assert recovery["recoveries"] == [] and recovery["skipped"] == 1


def test_a_dip_that_has_not_ended_is_reported_as_ongoing():
    moods = [7] * 15 + [3, 3]
    result = trends.analyse(make_logs(moods))
    assert result["recovery"]["ongoing_days"] == 2
    assert any("below your average for the last 2" in s for s in trends.plain_summary(result))


def test_summary_mentions_rhythm_and_bouncing_back():
    moods = [7] * 35
    for sunday in range(6, 35, 7):
        moods[sunday] = 9
    for start in (2, 9, 16):
        moods[start] = 3
    result = trends.analyse(make_logs(moods))
    text = " ".join(trends.plain_summary(result))
    assert "highest around Sunday" in text and "got back to average within the next day" in text
