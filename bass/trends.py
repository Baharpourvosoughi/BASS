"""Mood over time: simple, explainable summaries of one person's check-ins.

Every method here can be explained in a sentence or two:

moving average      The average of the last 7 days, recalculated each day.
                    It smooths out day-to-day ups and downs to show the overall direction.
                    Its lowest point marks the hardest week.
weekly trend        A straight line fitted through all daily moods (least squares).
                    Its slope tells how much mood changed per week on average.
period comparison   Average mood of the last 14 days vs the 14 days before.
weekday averages    Average mood on each day of the week.
weekly rhythm       Cosinor analysis, a standard method in chronobiology (the study of
                    biological rhythms). A smooth 7-day wave is fitted to the daily
                    moods. Its highest and lowest points show which days of the week
                    tend to be best and worst, and how far apart they are.
bouncing back       Recovery time. A "dip" is a day at least 1 point below the person's
                    own average mood. We count how many days it takes for mood to get
                    back to that average. Short recovery times suggest the person
                    bounces back quickly from bad days.
correlations        Spearman correlation between mood and each factor on the same
                    day (-1 to +1). Spearman works on ranks, which suits 1-10 ratings.
activity and mood   Average mood on the day AFTER days when at least one suggested
                    activity was completed, vs the day after days when none was.
                    This is the core idea of Behavioral Activation, in its simplest form.
                    We also show the mood ON those days. If active days were already
                    better days, part of the next-day difference comes from that, not
                    from the activity, and the summary says so.

These are patterns in one person's own data. They are not causes and not a diagnosis.
"""

import numpy as np
import pandas as pd

from bass import config

DAY_NAMES = {"Mon": "Monday", "Tue": "Tuesday", "Wed": "Wednesday", "Thu": "Thursday",
             "Fri": "Friday", "Sat": "Saturday", "Sun": "Sunday"}

FACTORS = {
    "sleep_hours": "sleep (night before)",
    "stress": "stress",
    "energy": "energy",
    "exercise_minutes": "physical activity",
    "social_interaction": "social contact",
}


def build_daily_table(logs, completed_counts=None):
    """One row per calendar day from the first to the last check-in.

    Days without a check-in stay in the table as empty rows, so "yesterday"
    always means the previous calendar day. `completed_counts` maps a date to
    the number of suggestions completed that day.
    """
    if not logs:
        return pd.DataFrame()
    table = pd.DataFrame(logs)
    table["log_date"] = pd.to_datetime(table["log_date"])
    table = table.set_index("log_date").sort_index()
    all_days = pd.date_range(table.index.min(), table.index.max(), freq="D")
    table = table.reindex(all_days)
    table.index.name = "date"
    if completed_counts is not None:
        completed = pd.Series({pd.Timestamp(d): n for d, n in completed_counts.items()}, dtype=float)
        table["completed"] = completed.reindex(all_days)
    columns = ["mood", *FACTORS] + (["completed"] if completed_counts is not None else [])
    return table[columns].astype(float)


def moving_average(series, window=None):
    """Average of the last `window` days for each day (needs at least 3 check-ins in the window)."""
    window = window or config.ROLLING_WINDOW_DAYS
    return series.rolling(window, min_periods=3).mean()


def weekly_trend(series):
    """Fit a straight line through the daily values; return its slope in points per week."""
    observed = series.dropna()
    if len(observed) < config.MIN_DAYS_FOR_TRENDS:
        return None
    day_numbers = (observed.index - observed.index[0]).days
    slope_per_day, intercept = np.polyfit(day_numbers, observed.to_numpy(), deg=1)
    slope_per_week = float(slope_per_day * 7)
    if slope_per_week >= 0.1:
        direction = "improving"
    elif slope_per_week <= -0.1:
        direction = "declining"
    else:
        direction = "fairly stable"
    return {"slope_per_week": slope_per_week, "direction": direction, "days": len(observed),
            "line_start": float(intercept), "line_end": float(intercept + slope_per_day * day_numbers[-1])}


def compare_periods(series, days=None):
    """Average of the most recent `days` days vs the `days` days before them."""
    days = days or config.COMPARISON_PERIOD_DAYS
    end = series.index.max()
    recent = series[series.index > end - pd.Timedelta(days=days)].dropna()
    earlier = series[(series.index <= end - pd.Timedelta(days=days))
                     & (series.index > end - pd.Timedelta(days=2 * days))].dropna()
    if len(recent) < 5 or len(earlier) < 5:
        return None
    return {"recent_mean": float(recent.mean()), "earlier_mean": float(earlier.mean()),
            "difference": float(recent.mean() - earlier.mean()),
            "recent_days": len(recent), "earlier_days": len(earlier), "period_days": days}


def weekday_averages(series):
    """Average mood for Monday ... Sunday (None if there is no data for that day)."""
    observed = series.dropna()
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    means = observed.groupby(observed.index.day_of_week).mean()
    return {names[i]: (float(means[i]) if i in means.index else None) for i in range(7)}


def weekly_rhythm(series):
    """Cosinor analysis with a 7-day period.

    The model is   mood = level + a * cos(angle) + b * sin(angle),
    where angle goes once around the circle each week (Monday = 0). The three
    numbers are found by least squares, like a straight-line fit. Together, a
    and b describe one smooth wave with a single high point and a single low
    point in the week.

    Returns None with fewer than MIN_DAYS_FOR_RHYTHM check-ins.
    """
    observed = series.dropna()
    if len(observed) < config.MIN_DAYS_FOR_RHYTHM:
        return None

    angle = 2 * np.pi * observed.index.day_of_week.to_numpy() / 7
    design = np.column_stack([np.ones(len(observed)), np.cos(angle), np.sin(angle)])
    (level, a, b), *_ = np.linalg.lstsq(design, observed.to_numpy(), rcond=None)

    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    wave = {name: float(level + a * np.cos(2 * np.pi * i / 7) + b * np.sin(2 * np.pi * i / 7))
            for i, name in enumerate(names)}
    peak, low = max(wave, key=wave.get), min(wave, key=wave.get)
    swing = wave[peak] - wave[low]

    # Share of the day-to-day ups and downs that the weekly wave accounts for (0 to 1).
    fitted = design @ np.array([level, a, b])
    total = ((observed - observed.mean()) ** 2).sum()
    explained = float(1 - ((observed - fitted) ** 2).sum() / total) if total > 0 else 0.0

    return {"wave": wave, "peak_day": peak, "low_day": low, "swing": float(swing),
            "amplitude": float(np.hypot(a, b)), "explained": explained, "days": len(observed),
            "clear": swing >= config.MEANINGFUL_WEEKLY_SWING}


def recovery_times(series):
    """How many days it takes to get back to your own average after a dip.

    A dip starts on a day with mood at or below (average - DIP_BELOW_AVERAGE).
    Recovery is the number of days until mood is back at the average or higher:
    1 means the very next day was already back to average.

    A missing check-in during a dip means we do not know when the dip ended, so
    that dip is left out (counted in "skipped"). A dip that has not ended yet
    is reported separately as "ongoing_days".
    """
    observed = series.dropna()
    if len(observed) < config.MIN_DAYS_FOR_TRENDS:
        return None
    average = float(observed.mean())
    dip_level = average - config.DIP_BELOW_AVERAGE
    values = series.to_numpy()

    recoveries, skipped, ongoing_days = [], 0, None
    day = 0
    while day < len(values):
        if np.isnan(values[day]) or values[day] > dip_level:
            day += 1
            continue
        # A dip starts here. Walk forward until mood is back to average.
        later = day + 1
        while later < len(values) and not np.isnan(values[later]) and values[later] < average:
            later += 1
        if later == len(values):
            ongoing_days = later - day          # still in the dip at the last check-in
        elif np.isnan(values[later]):
            skipped += 1                        # a missing day: the end of the dip is unknown
        else:
            recoveries.append(later - day)
        day = later + 1

    return {"average": average, "dip_level": dip_level, "recoveries": recoveries,
            "dips": len(recoveries),
            "usual_days": float(np.median(recoveries)) if recoveries else None,
            "longest_days": max(recoveries) if recoveries else None,
            "skipped": skipped, "ongoing_days": ongoing_days,
            "enough": len(recoveries) >= config.MIN_DIPS_FOR_RECOVERY}


def correlations(table):
    """Spearman correlation between mood and each factor on the same day."""
    results = []
    for column, label in FACTORS.items():
        pair = table[["mood", column]].dropna()
        if len(pair) < config.MIN_PAIRS_FOR_CORRELATION or pair[column].nunique() < 2 or pair["mood"].nunique() < 2:
            continue
        r = float(pair["mood"].corr(pair[column], method="spearman"))
        results.append({"factor": column, "label": label, "r": r, "days": len(pair),
                        "meaningful": abs(r) >= config.MEANINGFUL_CORRELATION})
    return sorted(results, key=lambda x: -abs(x["r"]))


def activity_and_next_day_mood(table):
    """Average next-day mood after days with and without a completed activity."""
    if "completed" not in table:
        return None
    pairs = pd.DataFrame({"did_activity": table["completed"] > 0,
                          "answered": table["completed"].notna(),
                          "mood": table["mood"],
                          "next_mood": table["mood"].shift(-1)})
    pairs = pairs[pairs["answered"] & pairs["next_mood"].notna() & pairs["mood"].notna()]
    active, inactive = pairs[pairs["did_activity"]], pairs[~pairs["did_activity"]]
    if len(active) < 5 or len(inactive) < 5:
        return None
    return {"after_active": float(active["next_mood"].mean()),
            "after_inactive": float(inactive["next_mood"].mean()),
            "difference": float(active["next_mood"].mean() - inactive["next_mood"].mean()),
            # mood on the active / inactive days themselves
            "on_active": float(active["mood"].mean()),
            "on_inactive": float(inactive["mood"].mean()),
            "same_day_difference": float(active["mood"].mean() - inactive["mood"].mean()),
            "active_days": len(active), "inactive_days": len(inactive)}


def overview(series):
    """Basic facts, including the hardest week (the lowest 7-day average)."""
    observed = series.dropna()
    low = observed <= config.LOW_MOOD_THRESHOLD
    weekly = moving_average(series).dropna()
    return {"days": len(observed), "mean": float(observed.mean()), "lowest": float(observed.min()),
            "highest": float(observed.max()), "low_days": int(low.sum()),
            "hardest_week_end": weekly.idxmin().date().isoformat() if len(weekly) else None,
            "hardest_week_mean": float(weekly.min()) if len(weekly) else None,
            "first_date": series.index.min().date().isoformat(),
            "last_date": series.index.max().date().isoformat()}


def analyse(logs, completed_counts=None):
    """Run every summary. Returns None when there are too few check-ins."""
    if len(logs) < config.MIN_DAYS_FOR_TRENDS:
        return None
    table = build_daily_table(logs, completed_counts)
    mood = table["mood"]
    return {
        "table": table,
        "moving_average": moving_average(mood),
        "overview": overview(mood),
        "trend": weekly_trend(mood),
        "periods": compare_periods(mood),
        "weekdays": weekday_averages(mood),
        "rhythm": weekly_rhythm(mood),
        "recovery": recovery_times(mood),
        "correlations": correlations(table),
        "activity": activity_and_next_day_mood(table),
    }


def plain_summary(result):
    """A few plain sentences describing the results."""
    sentences = []
    o = result["overview"]
    sentences.append(f"Over {o['days']} check-ins your average mood was {o['mean']:.1f} out of 10.")

    if o["hardest_week_end"] and o["hardest_week_mean"] < o["mean"] - 1:
        sentences.append(f"Your hardest stretch was the week ending {o['hardest_week_end']} "
                         f"(7-day average {o['hardest_week_mean']:.1f}).")

    t = result["trend"]
    if t:
        if t["direction"] == "fairly stable":
            sentences.append("Overall, your mood has been fairly stable.")
        else:
            sentences.append(f"Overall, your mood has been {t['direction']}, by about "
                             f"{abs(t['slope_per_week']):.1f} points per week.")

    p = result["periods"]
    if p and abs(p["difference"]) >= 0.5:
        word = "higher" if p["difference"] > 0 else "lower"
        sentences.append(f"The last {p['period_days']} days were {word} than the {p['period_days']} days before "
                         f"({p['recent_mean']:.1f} vs {p['earlier_mean']:.1f}).")

    r = result["rhythm"]
    if r and r["clear"]:
        sentences.append(f"Your mood follows a weekly rhythm: highest around {DAY_NAMES[r['peak_day']]}, "
                         f"lowest around {DAY_NAMES[r['low_day']]}, about {r['swing']:.1f} points apart.")

    rec = result["recovery"]
    if rec and rec["enough"]:
        usual = rec["usual_days"]
        usual_text = "the next day" if usual <= 1 else f"about {usual:g} days"
        sentences.append(f"After a dip (a day at least {config.DIP_BELOW_AVERAGE:g} point below your average of "
                         f"{rec['average']:.1f}), your mood usually got back to average within {usual_text}. "
                         f"The longest dip lasted {rec['longest_days']} days.")
    if rec and rec["ongoing_days"]:
        sentences.append(f"Your mood has been below your average for the last {rec['ongoing_days']} day(s).")

    for c in result["correlations"]:
        if c["meaningful"]:
            word = "higher" if c["r"] > 0 else "lower"
            sentences.append(f"Days with more {c['label']} tended to have {word} mood (r = {c['r']:+.2f}).")

    a = result["activity"]
    if a:
        if a["difference"] >= 0.3:
            sentences.append(f"On days after you completed a suggested activity, your mood averaged "
                             f"{a['after_active']:.1f}, compared with {a['after_inactive']:.1f} after days "
                             f"without one.")
            if a["same_day_difference"] >= 0.5:
                sentences.append(f"But your mood was already higher on the active days themselves "
                                 f"({a['on_active']:.1f} vs {a['on_inactive']:.1f}), so part of this "
                                 f"difference may come from active days simply being better days.")
        else:
            sentences.append("So far, next-day mood looks similar whether or not you completed an activity.")
    return sentences
