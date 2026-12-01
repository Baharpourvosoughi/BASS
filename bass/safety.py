"""Gentle safety check.

If mood has been low for several days in a row, the app shows a short, caring
message with places to get support. BASS does not diagnose anything and does
not contact anyone; it only makes sure support information is easy to find.
"""

from datetime import date, timedelta

from bass import config


def low_mood_streak(logs, today=None):
    """Number of consecutive days, ending today or yesterday, with mood at or below the threshold.

    A missing check-in ends the streak, because we do not know how that day went.
    `logs` are dicts with "log_date" and "mood".
    """
    mood_by_date = {log["log_date"]: log["mood"] for log in logs}
    day = today or date.today()
    if day.isoformat() not in mood_by_date:
        day -= timedelta(days=1)  # today's check-in may simply not be done yet

    streak = 0
    while mood_by_date.get(day.isoformat()) is not None and mood_by_date[day.isoformat()] <= config.LOW_MOOD_THRESHOLD:
        streak += 1
        day -= timedelta(days=1)
    return streak


def support_message(logs, today=None):
    """The message to show, or None if no message is needed."""
    streak = low_mood_streak(logs, today)
    if streak < config.LOW_MOOD_STREAK_DAYS:
        return None
    return {
        "title": "It looks like the last few days have been hard",
        "text": (f"Your mood has been {config.LOW_MOOD_THRESHOLD} or lower for {streak} days in a row. "
                 "You don't have to handle this alone. Reaching out can help:"),
        "resources": config.SUPPORT_RESOURCES,
    }
