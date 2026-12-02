# BASS Architecture

This document explains how BASS works, file by file. For a short overview of the project and its results, see the [README](../README.md).

---

## 1. Overview

```
User  →  bass/cli.py  or  app/dashboard.py        (interfaces)
                    │
                    ▼
             bass/service.py                       (connects the parts)
          ┌─────────┼──────────────┐
          ▼         ▼              ▼
     bass/db.py  bass/recommender.py  bass/model.py
     (storage)   (scoring)            (optional prediction)
          │
          ├── bass/trends.py     (mood over time)
          ├── bass/safety.py     (support message)
          ├── bass/privacy.py    (export and delete)
          └── bass/online_demo.py (private demo copies for the online version)

All settings:     bass/config.py
Task library:     bass/task_catalog.py
```

### A day in BASS

1. **Check-in.** The user rates mood, energy, stress, sleep, contact with people and physical activity. `db.py` stores it (one check-in per day).
2. **Suggestions.** `service.py` reads the user's history from the database and passes it, with today's check-in, to `recommender.py`, which picks three tasks. They are saved as *pending*. The list is made once per day.
3. **Answers.** Later, the user answers each suggestion: done, not done, too hard, or not relevant. These answers change future suggestions.
4. **Reflection.** The *Mood over time* view uses `trends.py` to summarise patterns. `safety.py` checks for a run of low-mood days.

---

## 2. The core package: `bass/`

### `config.py`: all settings in one place

Every number that shapes the app's behaviour lives here, so each one is easy to find, explain and change.

| Group | Settings |
|---|---|
| Paths | Database `data/app.db` (override with `BASS_DB_PATH`), demo database `data/demo.db`, one model file per database named after it, e.g. `models/app_completion_model.joblib` and `models/demo_completion_model.joblib` (override with `BASS_MODEL_PATH`), exports `exports/` |
| Suggestions | 3 per day; tasks completed in the last 3 days are skipped; preference weight 4; prior 2 of 4; model weight 3; variety bonus 1 over 7 days; feedback penalties −1 (too hard), −2 (not relevant), at most −4 |
| Mood over time | 7-day moving average; 14-day comparison periods; at least 10 check-ins; at least 14 day-pairs for a correlation; ±0.3 to report a correlation; weekly rhythm needs 14 check-ins and is reported when the best and worst weekday differ by 1 point or more; a dip is 1 point below the person's own average, and a usual recovery time needs 3 finished dips |
| Safety | Mood ≤ 4 counts as low; 3 low days in a row shows support resources; the resource text (988 in Canada; 123 and 1480 in Iran) |

### `task_catalog.py`: the task library

Data only, no logic.

- `CATEGORIES`: nine areas of life, adapted from the life areas of the BATD-R protocol (Lejuez et al., 2011), each with a label and a one-line description.
- `TASKS`: 72 tasks, eight per area, written for this prototype. Each has a name, area, difficulty (1–3), energy required (1–3), social level (1–3), duration in minutes, and activity type (`pleasure`, `mastery` or `both`).
- `category_label()`: turns a key into a readable name, e.g. `movement` → "Physical Activity".

Tasks the user adds are stored in the database, not here.

### `db.py`: local storage (SQLite)

All data is kept in one file on the user's computer.

| Table | Contents |
|---|---|
| `users` | The user (in practice one person per computer) |
| `daily_logs` | Check-ins. A unique index on (user, date) allows one per day; a second check-in replaces the first |
| `tasks` | Library and custom tasks. `source` is `catalog`, `custom` or `retired`; `is_hidden` hides a task from suggestions |
| `recommendations` | Every suggestion shown: task, date, reason, score, predicted probability, status, time of answer, and `based_on_date` (the date of the check-in it was made from) |

**Recommendation status**

| Status | Meaning | Counts as completed? |
|---|---|---|
| `pending` | Shown, not answered yet | – |
| `completed` | The user did it | yes |
| `not_completed` | The user did not do it | no |
| `too_hard` | Not done; the user said it was too hard | no |
| `not_relevant` | Not done; the user said it does not fit them | no |
| `unknown` | Shown before answers were recorded (older databases) | – |

**Main functions**

- `init_db()`: creates the tables, upgrades older databases (adds missing columns, keeps only the latest check-in per day, fills in `based_on_date`), and syncs the library with `task_catalog.py`. A library task removed from the catalog is marked `retired` rather than deleted, so old records still work. Safe to run every time the app starts.
- Check-ins: `save_daily_log`, `get_log`, `get_latest_log`, `get_logs`.
- Tasks: `get_tasks`, `add_custom_task`, `set_task_hidden`, `delete_custom_task` (custom tasks only). The last two return `False` if no such task exists.
- Suggestions: `save_recommendation`, `get_pending_recommendations`, `answer_recommendation`, `get_suggestions_made_on`.
- What the recommender needs:
  - `get_recently_completed_task_ids`: tasks done in the last 3 days
  - `get_recent_categories`: areas suggested in the past week
  - `get_category_history`: per area, (completed, answered)
  - `get_task_feedback`: per task, the number of "too hard" and "not relevant" answers
- For analysis and the model: `get_daily_completed_counts`, `get_answered_recommendations` (answers joined with the check-in each suggestion was based on, and the task's attributes).

### `recommender.py`: choosing suggestions

This module only calculates; it never touches the database. The terminal app, the dashboard and the simulation all use the same code, and it is easy to test.

**Score of a task**

```
score = 1 + rule points + variety bonus + preference points + model points − feedback penalty
```

**1. Rule points** (`rule_points`) compare the task with today's check-in:

| If today... | Tasks that... | Points |
|---|---|---|
| energy ≤ 4 | need low energy | +3 |
| energy ≤ 4 | need high energy | −2 |
| sleep < 6 h | need high energy | −1 |
| energy ≥ 7 and mood ≥ 6 | are demanding (difficulty 3) | +1 |
| mood ≥ 5, energy ≥ 5, stress ≤ 6 | give mastery, in Study & Work, Home or Values | +1 |
| stress ≥ 7 | are in Mind & Emotions, Self-Care or Nature | +3 |
| contact with people ≤ 2 | involve people (social level ≥ 2) | +2 |
| exercise < 15 min | are in Physical Activity / Nature | +2 / +1 |
| mood ≤ 4 | are easy to start (difficulty 1) | +2 |
| mood ≤ 4 | are enjoyable (pleasure or both) | +1 |

Each positive rule carries a plain-language reason.

**2. Variety bonus.** +1 if the task's area was not suggested in the past 7 days.

**3. Preference points** (`completion_rate`, `preference_points`):

```
rate       = (completed in this area + 2) / (answered in this area + 4)
preference = 4 × (rate − 0.5)
```

The rate starts at 50% with no history and moves toward the observed rate as answers come in, so one or two answers cannot swing it too far. Because failures count as much as successes, an area is not favoured just because it was suggested often.

**4. Model points.** If a model is available: 3 × predicted probability of completion.

**5. Feedback penalty** (`feedback_penalty`): −1 per "too hard", −2 per "not relevant", at most −4.

**Choosing** (`suggest`)

1. Remove tasks completed in the last 3 days.
2. Sort by score. Exact ties are broken by a random number seeded with the user and the date, so the order is the same all day and equally good tasks take turns across days.
3. Take the best tasks with **at most one per area** and **at most one demanding task** until there are three. If too few areas are left (for example after hiding many tasks), fill up with the next best.

**The reason shown** is the strongest positive rule. With no positive rule, it is "you often complete tasks like this" (when preference points > 0.5), "something different from this week" (when the variety bonus applies), or "a gentle option for today".

**Worked example**

Check-in: mood 3, energy 3, stress 8, sleep 5.5 h, contact 1, exercise 0 min.
Task: *Take 10 slow breaths* (Mind & Emotions, difficulty 1, energy 1, social 1, mastery).

| Part | Why | Points |
|---|---|---|
| Start | | 1 |
| Rules | low energy + light task (+3), high stress + calming area (+3), low mood + easy task (+2) | 8 |
| Variety | area not suggested this week | 1 |
| Preference | no history yet, rate 50% | 0 |
| Model | none | 0 |
| Feedback | none | 0 |
| **Score** | | **10** |

Reason shown: *fits your low energy today*.
If this user had completed only 1 of 6 earlier Mind & Emotions suggestions, the rate would be (1 + 2)/(6 + 4) = 0.3, preference points 4 × (0.3 − 0.5) = −0.8, and the score 9.2.

### `model.py`: the optional completion model

- `load_model()`: loads the model file for the database in use (see `config.model_path`), and uses it only if the file exists, loads correctly, was trained on the expected six features, and has seen both outcomes. Otherwise it returns `None` and a short reason (e.g. "no trained model yet"); the app works without it.
- `predict_probabilities()`: predicts the probability of completion for all tasks in one call.

Features, in order: mood, energy, stress, difficulty, energy required, social level.

### `service.py`: connecting the parts

Both interfaces call these functions, so the steps for producing suggestions are written in one place.

- `build_context()`: collects the user's history from the database into a `Context` (recently completed tasks, areas suggested this week, completion counts per area, feedback per task).
- `todays_suggestions()`:
  1. Uses today's check-in, or the latest one if there is none today.
  2. Loads this database's model, if any, and predicts probabilities.
  3. If suggestions were already made today, returns **the same list with the same reasons**, re-scored for display.
  4. Otherwise picks three new tasks (hidden tasks excluded) and saves them as pending, together with the date of the check-in they were based on. This keeps suggestions made from yesterday's check-in linked to the right check-in for the model and the study export.

### `trends.py`: mood over time

| Function | What it does |
|---|---|
| `build_daily_table` | One row per calendar day; days without a check-in stay as empty rows, so "yesterday" always means the previous day |
| `moving_average` | Average of the last 7 days (at least 3 check-ins in the window) |
| `weekly_trend` | Least-squares straight line through daily moods; slope reported per week; under ±0.1 per week counts as "fairly stable" |
| `compare_periods` | Average of the last 14 days vs the 14 days before (at least 5 check-ins in each) |
| `weekday_averages` | Average mood for each day of the week |
| `weekly_rhythm` | **Cosinor analysis.** Fits `mood = level + a·cos(angle) + b·sin(angle)` by least squares, where the angle goes once around the circle each week. Returns the fitted wave for each weekday, the highest and lowest day, the swing between them, and the share of day-to-day variation the wave explains. Needs 14 check-ins; a swing of 1 point or more counts as a clear rhythm |
| `recovery_times` | **Bouncing back.** A dip starts on a day at least 1 point below the person's own average; recovery is the number of days until mood is back at the average (1 = the next day). A missing check-in inside a dip leaves that dip out (`skipped`); a dip that has not ended yet is reported as `ongoing_days`. Returns all recovery times, the usual (median) and the longest |
| `correlations` | Spearman correlation between mood and sleep, stress, energy, physical activity and social contact on the same day; needs 14 days; ±0.3 or more is a finding |
| `activity_and_next_day_mood` | Average next-day mood after days with at least one completed suggestion vs days with none (at least 5 days in each group), and the mood on those days themselves. If active days were already better days, the summary says that part of the difference may come from that |
| `overview` | Average, lowest and highest mood, number of low days, and the hardest week (lowest 7-day average) |
| `analyse` | Runs all of the above; returns `None` with fewer than 10 check-ins |
| `plain_summary` | Turns the results into a few plain sentences |

All results are described as patterns in the user's own data, not causes.

Dips are measured against the person's own average, while the safety check uses a fixed level (mood ≤ 4). This is on purpose: a dip describes what is unusual *for this person*, but support resources should be shown whatever a person's usual mood is.

### `safety.py`: support message

- `low_mood_streak()`: counts consecutive days with mood ≤ 4, ending today (or yesterday if today's check-in is not done yet). A day without a check-in ends the streak, because we do not know how that day went.
- `support_message()`: returns a short, caring message with support resources when the streak is 3 days or more.

BASS does not diagnose and does not contact anyone.

### `privacy.py`: the user's control over their data

- `export_my_data()`: writes three CSV files (check-ins, suggestions, custom tasks) to `exports/`.
- `export_for_study()`: a coded export for a pilot study (coded rather than fully anonymous, because the researcher keeps a separate list linking codes to names until the pilot ends). Dates become day numbers (day 0 = first check-in), custom task names are removed (only area and ratings are kept), and files are named only by the participant code, e.g. `study_P07_checkins.csv` and `study_P07_suggestions.csv`.
- `delete_all_my_data()`: deletes all check-ins, suggestions and custom tasks, un-hides library tasks, and deletes this database's model file, since it was learned from this data.

### `online_demo.py`: the public online demo

On a website (Streamlit Community Cloud) many visitors use the same running app at once, so they must not share one database. When the setting `BASS_ONLINE_DEMO = "true"` is present (set in the app's Secrets on Streamlit Cloud):

- `build_template()` creates the 90-day demo database (`experiments/seed_demo_data.py`) and trains its model (`experiments/train_model.py`) once, when the app starts. The dashboard caches it with `st.cache_resource`.
- `new_visitor_copy()` gives each visitor (each browser session) their own copy of the database and model. Whatever a visitor enters changes only their copy.
- `remove_old_copies()` deletes copies older than 6 hours.
- `use_temporary_models_folder()` and `export_folder()` keep models and exports in the server's temporary folder, never in the project's `data/`, `models/` or `exports/` folders.

The dashboard then passes the visitor's database to every function (`path=...`), shows a banner saying it is a demo with synthetic data, and adapts the text on the *My data* page. Without the setting, for example on your own computer, nothing changes.

### `simulation.py`: made-up people for testing the logic

- `Person`: hidden traits of a made-up person (base mood, activation effect, motivation, social avoidance, liking for each area).
- `make_days()`: 60 days generated in advance (sleep, stress, exercise, contact, and a random "luck" value per task). The same days are reused for every policy, so comparisons are fair.
- `chance_of_completing()`: the true probability that this person completes this task today (a logistic model).
- Policies:
  - **Random**: three random tasks
  - **Rules only**: BASS's rules, nothing learned
  - **BASS**: rules + personal completion rates + variety
  - **BASS + model**: as BASS, plus a model trained on a *different* group of made-up people
- `live()`: runs one person through 60 days under one policy. Reports completion rate, top-area share (share of completed activities from the person's most common area; lower = more balanced) and average mood over the last 14 days.
- `run()`: trains the model on a separate group, then runs every policy for every person. `social_avoidance=False` runs the same study with everyone's social avoidance set to zero, to check how much the results depend on that assumption.

### `cli.py`: terminal interface

The main menu has seven options: daily check-in, today's suggestions, answer earlier suggestions, mood over time, my tasks, my data and privacy, and exit.

- Answering suggestions: one key per suggestion: `d` done, `n` not done, `h` too hard, `r` not relevant, Enter to answer later.
- Mood over time: a one-line bar chart (▁▂▃▅▇) of daily mood and the 7-day average, a summary table, weekday averages with the weekly rhythm, bouncing back, a correlation table and plain sentences.
- My tasks: browse, add, hide, show, delete your own tasks. An unknown task ID gives a clear message.
- The support message is checked at start-up, after a check-in and on the mood screen.

---

## 3. Entry points

| File | Purpose |
|---|---|
| `main.py` | Starts the terminal app: `python main.py` |
| `app/dashboard.py` | Web dashboard: `streamlit run app/dashboard.py` |
| `.streamlit/config.toml` | Dashboard settings: only this computer can open it (`address = "localhost"`), no usage statistics are sent, and the blue colour theme |
| `.gitignore` | Keeps `data/`, `models/`, `exports/` and `pilot/data/` out of Git, because they contain personal data |

### Dashboard pages

1. **Daily check-in**: sliders and inputs; saving again the same day replaces the answers.
2. **Suggestions**: three cards with area, time, effort and reason; *How was this chosen?* shows the score broken into parts. Below, a form to answer pending suggestions.
3. **Mood over time**: four headline numbers; a chart with daily mood (grey dots), 7-day average (blue line) and trend line (orange dashed); weekday averages (blue bars) with the fitted weekly wave (orange line); correlations; *Bouncing back* (number of dips, usual and longest recovery time); plain sentences.
4. **My tasks**: tasks grouped by area with a *Use* tick box to hide or show them; a form to add your own task; deleting your own tasks.
5. **My data**: where the data is stored, CSV export, study export (each downloaded as one .zip file), and delete everything (type DELETE to confirm).

In the online demo, every page also shows a banner: synthetic data, a private temporary copy, and no real personal information please.

---

## 4. Research scripts: `experiments/`

| Script | What it does |
|---|---|
| `seed_demo_data.py` | Creates 90 days of synthetic use in `data/demo.db`, always ending on the same date (1 December 2026) so the results are the same every time: check-ins, three real suggestions per day and an answer to each. Two patterns are planted on purpose: each completed activity raises next-day mood by 0.35, and there is a stressful period in the middle. Always starts from an empty demo database and never touches real data. |
| `train_model.py` | Loads all answered suggestions with their check-in (default: your own database; use `--db data/demo.db` for the demo). Trains a logistic regression on the first 80% of days and tests it on the last 20%. Reports accuracy and AUC next to a baseline that always predicts the overall rate, prints the coefficients, then refits on all data and saves the model as that database's model file. Needs at least 30 answers and both outcomes. |
| `simulation_study.py` | Runs the simulation for 150 people. Reports each policy's average with a 95% interval (mean ± 1.96 × standard error), and head-to-head comparisons: the average per-person difference with a 95% interval and for how many people one policy was higher. Then runs it again with no social avoidance. Saves `results/simulation_results.csv`, `results/simulation_no_social_avoidance.csv` and `docs/figures/simulation.png`. |
| `pilot_summary.py` | Reads the coded study files from `pilot/data/`. Reports per participant (check-ins, completion rate, share of too hard and not relevant, mood in the first and last week) and completion by area for the group. Descriptive only. |

---

## 5. Other folders

| Path | Contents |
|---|---|
| `pilot/` | Pilot protocol (5–10 people, two weeks), consent form, end-of-study questionnaire |
| `tests/` | 57 automated tests (`python -m pytest`). `conftest.py` gives every test its own empty database. Covered: storage and upgrading older databases, rules and choosing, mood summaries (including a weekly rhythm with a known best day and dips with known recovery times), the safety check, the study export (no dates or custom text, suggestions from yesterday's check-in kept), one model file per database, the fixed demo data, the online demo (separate copies per visitor, old copies removed), and the simulation |
| `docs/` | This document, the technical report, figures and screenshots |
| `results/` | Simulation results |
| `data/`, `models/`, `exports/`, `pilot/data/` | Created when the app runs; excluded from Git by `.gitignore` because they contain personal data |
| `requirements.txt`, `pyproject.toml` | Dependencies |
| `Makefile` | Shortcuts: `make demo`, `make demo-dashboard`, `make simulation`, `make test`, `make clean-demo` (removes only the demo database and its model) |
