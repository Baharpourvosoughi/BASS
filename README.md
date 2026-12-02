# BASS: Behavioral Activation Support System

A research prototype that suggests small, realistic activities based on how a person feels each day, learns from what they actually do, and helps them see how their mood changes over time.

> BASS is a student research prototype. It is **not** a medical device, a diagnosis tool or a replacement for professional care.

**Try it online:** [bassdemo.streamlit.app](https://bassdemo.streamlit.app). The online demo uses synthetic data, and every visitor gets a private, temporary copy, so you can try everything.

![Mood over time](docs/figures/dashboard_mood_over_time.png)

---

## The idea

**Behavioral Activation (BA)** is an evidence-based approach to low mood. When people feel low, they tend to do less, which makes them feel worse. BA breaks this cycle with small, manageable activities, especially ones that bring enjoyment or a sense of accomplishment.

The hard part is choosing activities that are both **helpful** and **realistic for today**. A 30-minute run is helpful, but not on a day with no energy. BASS asks:

> Can an app use a person's daily check-in and their own history to suggest activities they are more likely to actually do?

---

## What BASS does

| Part | What it does |
|---|---|
| **Daily check-in** | Six quick ratings: mood, energy, stress, sleep, contact with people, physical activity. |
| **Task library** | 72 small activities in 9 areas of life. The areas are adapted from the BATD-R protocol; the tasks were written for this prototype. Users can add their own tasks and hide ones that don't fit. |
| **Suggestions** | Three activities a day from three different areas, each with a plain-language reason. The list is made once a day and stays the same until tomorrow. |
| **Feedback** | For each suggestion: done, not done, too hard, or not relevant. BASS learns from every answer. |
| **Mood over time** | Charts and a few plain sentences about the person's own patterns, including their weekly rhythm and how quickly they bounce back after a dip. |
| **Safety** | If mood stays low for 3 days in a row, BASS shows support resources. |
| **Privacy** | All data stays on the user's computer. Export to CSV, a coded export for a study (no names or dates), or delete everything. |

It runs as a **terminal app** or a **web dashboard** on the user's own computer; both use the same code and data.

---

## How suggestions are chosen

Every task gets a score made of a few simple parts ([`bass/recommender.py`](bass/recommender.py)):

```
score = 1
      + rule points          how well the task fits today's check-in
      + variety bonus        +1 if its area was not suggested this week
      + preference points    4 × (this person's completion rate in this area − 50%)
      + model points         3 × predicted chance of completion   (optional)
      − feedback penalty     −1 per "too hard", −2 per "not relevant" (at most −4)
```

The three highest-scoring tasks are suggested, **one per area of life** and **at most one demanding task**.

**Rule points** compare the task with today's check-in:

| If today... | then... | points |
|---|---|---|
| energy ≤ 4 | low-energy tasks | +3 |
| energy ≤ 4 | high-energy tasks | −2 |
| sleep < 6 hours | high-energy tasks | −1 |
| energy ≥ 7 and mood ≥ 6 | demanding tasks | +1 |
| mood, energy ≥ 5 and stress ≤ 6 | productive tasks (study, home, values) | +1 |
| stress ≥ 7 | calming areas (mind, self-care, nature) | +3 |
| contact with people ≤ 2 | social tasks | +2 |
| exercise < 15 min | movement / nature | +2 / +1 |
| mood ≤ 4 | easy-to-start tasks | +2 |
| mood ≤ 4 | enjoyable tasks | +1 |

**Preference points** use the person's own completion rate in each area. The rate starts at 50% (as if 2 of 4 were done) and moves toward the real rate as answers come in: `(completed + 2) / (answered + 4)`. This way one or two answers cannot swing it too far, and an area is not favoured just because it was suggested often.

**The optional model** is a logistic regression that predicts the chance of completing a task from the day's mood, energy and stress and the task's difficulty, energy and social level ([`experiments/train_model.py`](experiments/train_model.py)).

---

## Mood over time

All methods are deliberately simple ([`bass/trends.py`](bass/trends.py)):

| Shown | Method |
|---|---|
| 7-day average | Average of the last 7 days, recalculated each day; its lowest point marks the hardest week |
| Trend | Slope of a straight line fitted through all daily moods, in points per week |
| Recent change | Average of the last 14 days vs the 14 days before |
| By weekday | Average mood for each weekday |
| Weekly rhythm | **Cosinor analysis** (from chronobiology): a smooth 7-day wave fitted to daily mood by least squares. It shows the best and worst day of the week and how far apart they are; a difference of 1 point or more is reported. Needs 2 weeks of check-ins |
| Bouncing back | **Recovery time**: a *dip* is a day at least 1 point below the person's own average. BASS counts the days until mood is back to that average, and reports the usual (median) and the longest recovery time once there are at least 3 finished dips |
| What goes with mood | Spearman correlation between mood and each factor on the same day; ±0.3 or more is reported |
| Activity and mood | Average mood on the day *after* a completed activity vs the day after none |

![Weekly rhythm and bouncing back](docs/figures/dashboard_mood_rhythm.png)

Dips are measured against the person's **own** average, because a 5 is a hard day for someone who is usually at 8 but not for someone who is usually at 5. The safety check is different on purpose: it uses a fixed level (mood 4 or lower for 3 days in a row), because support resources should be shown whatever a person's usual mood is.

The last row of the table is the core idea of Behavioral Activation in its simplest form. Next to it, BASS also shows the mood **on** the active and inactive days themselves. If active days were already better days, part of the next-day difference comes from that and not from the activity, and the summary says so. All of these are described as patterns in the person's own data, not causes.

**Check on demo data.** The demo data ([`experiments/seed_demo_data.py`](experiments/seed_demo_data.py)) covers 90 fixed days (ending 1 December 2026, so the numbers are the same every time) and has two planted patterns: a stressful period in the middle, and a mood boost of 0.35 the day after each completed activity.

- BASS placed the hardest week inside the planted stressful period.
- **Bouncing back** found 10 dips. Mood was usually back to average within 2 days; the longest dip lasted 18 days, starting on the first day of the planted stressful period.
- **Weekly rhythm** found the highest mood around Sunday and the lowest around Thursday, 1.6 points apart. The demo's mood formula adds a weekend boost, so a weekend peak is what it should find.
- Next-day mood was higher after active days (6.5 vs 5.1). But mood on the active days themselves was also higher (6.4 vs 4.9), and only 12 days were inactive. So this simple comparison overstates the planted effect: much of the gap comes from active days already being better days. This is why BASS shows both numbers.

---

## Simulation study

Before testing with people, the logic was tested on **150 made-up people** ([`bass/simulation.py`](bass/simulation.py), [`experiments/simulation_study.py`](experiments/simulation_study.py)). Each one has their own hidden traits: which areas of life they like, how much they avoid social tasks, how motivated they are, and how much activities lift their mood. Each person lived the same 60 days under four policies:

| Policy | How it chooses | Completion rate | Top-area share* | Mood, last 2 weeks |
|---|---|---|---|---|
| Random | 3 random tasks | 0.67 | 0.17 | 6.47 |
| Rules only | today's check-in only | 0.65 | 0.24 | 6.45 |
| BASS | rules + personal rates + variety | 0.69 | 0.28 | 6.52 |
| BASS + model | as BASS, plus a model trained on *other* simulated people | 0.75 | 0.27 | 6.61 |

\* share of completed activities from the person's most common area; lower means more balanced.

![Simulation results](docs/figures/simulation.png)

Same people, same days, so they can be compared one by one (average of the per-person differences, with a 95% interval):

| Comparison | Completion rate | Higher for |
|---|---|---|
| Rules only − Random | −0.022 (−0.031 to −0.012) | 52 of 150 |
| BASS − Rules only | +0.039 (+0.033 to +0.045) | 126 of 150 |
| BASS + model − BASS | +0.061 (+0.055 to +0.068) | 139 of 150 |
| BASS + model − Random | +0.079 (+0.069 to +0.088) | 138 of 150 |

Mood in the last two weeks was 0.14 points higher with BASS + model than with Random (95% interval +0.11 to +0.17). That is consistent, but small.

**What this shows**
1. **Rules alone are not enough, if people avoid some helpful activities.** The rules push toward helpful activities (seeing people when isolated, moving when inactive) that are harder to do, so fewer get done than with random suggestions. This is the central tension in Behavioral Activation: helpful vs realistic. **But this result depends on one assumption of the simulation**: that people find social tasks harder. With no social avoidance, the gap almost disappears (−0.005, 95% interval −0.013 to +0.004).
2. **Learning from the person helps.** Personal completion rates bring BASS back above random.
3. **A model learned from other people helps more**, even for people it has never seen.
4. **There is a trade-off.** Learning makes suggestions lean toward areas the person likes (top-area share 0.27–0.28 vs 0.17 for random). The one-per-area rule and the variety bonus keep this in check.

These are made-up people whose behaviour follows rules chosen for the simulation. In particular, their true chance of completing a task follows the same kind of formula (logistic) and the same inputs as the BASS model, which makes things easy for the model. The results show that the logic works as intended, not that BASS helps real people.

---

## Pilot study materials

For a small usability pilot (5–10 people, two weeks), see [`pilot/`](pilot/): protocol, consent form and end-of-study questionnaire. Participants export a coded file (no names, dates or custom task text, identified only by a participant code) from *My data*, and [`experiments/pilot_summary.py`](experiments/pilot_summary.py) summarises all files. Publishing pilot results would require research ethics approval first.

---

## Getting started

Requires Python 3.10 or newer.

```bash
pip install -r requirements.txt

python main.py                         # terminal app
streamlit run app/dashboard.py         # web dashboard (opens http://localhost:8501)
```

Try it with demo data:

```bash
python experiments/seed_demo_data.py                      # 90 days of synthetic data in data/demo.db
python experiments/train_model.py --db data/demo.db       # optional completion model (saved as models/demo_completion_model.joblib)
BASS_DB_PATH=data/demo.db streamlit run app/dashboard.py
```

Each database has its own model file, so a model trained on demo data is never used on your own data. The dashboard only accepts connections from this computer and sends no usage statistics (see `.streamlit/config.toml`).

### Online demo

The public demo runs on [Streamlit Community Cloud](https://streamlit.io/cloud) from this repository (main file `app/dashboard.py`). It is switched on with one setting in the app's **Secrets**:

```toml
BASS_ONLINE_DEMO = "true"
```

In this mode ([`bass/online_demo.py`](bass/online_demo.py)) the demo database and its model are built once when the app starts, and every visitor works on their own temporary copy in the server's temporary folder. Visitors never see each other's input, reloading the page starts again, and old copies are deleted after a few hours. On your own computer the setting is absent, so the app uses your own data as usual.

### Other commands

`python experiments/simulation_study.py`, `python -m pytest` (57 tests). A `Makefile` has shortcuts (`make demo`, `make demo-dashboard`, `make simulation`, `make test`).

---

## Project structure

```
BASS/
├── main.py                  start the terminal app
├── app/dashboard.py         web dashboard (Streamlit)
├── bass/
│   ├── config.py            every setting in one place
│   ├── task_catalog.py      the 72-task library and 9 areas
│   ├── db.py                local SQLite storage
│   ├── recommender.py       scoring and choosing suggestions
│   ├── model.py             loading and using the optional model
│   ├── service.py           connects the database and the recommender
│   ├── trends.py            mood over time
│   ├── safety.py            low-mood check and support resources
│   ├── privacy.py           export and delete
│   ├── online_demo.py       private, temporary demo copies for the online version
│   ├── simulation.py        made-up people for testing the logic
│   └── cli.py               terminal interface
├── experiments/
│   ├── seed_demo_data.py    synthetic demo data
│   ├── train_model.py       train and evaluate the completion model
│   ├── simulation_study.py  compare suggestion policies
│   └── pilot_summary.py     summarise pilot study exports
├── pilot/                   protocol, consent form, questionnaire
├── .streamlit/config.toml   keeps the dashboard private to this computer
├── .gitignore               keeps personal data (data/, models/, exports/) out of Git
├── docs/                    figures, architecture, technical report
├── results/                 simulation results
└── tests/                   automated tests
```

---

## Limitations

- **No evidence with real people yet.** All results come from synthetic data.
- **Hand-set rules and weights.** They are reasonable design choices, not learned from data.
- **Tasks and their ratings were written by the author**, guided by Behavioral Activation principles, and are not yet validated with users.
- **Self-reported ratings only**, not validated questionnaires.
- **Patterns, not causes.** "Mood was higher after active days" can be explained partly by active days already being better days (see the demo check above), or by other things happening in a person's life.
- **Missing check-ins.** People may skip check-ins on their worst days, which would make mood look better than it was and can break the 3-day low-mood check.
- **The completion model on one person's data is weak.** On the 90-day demo it ranked tasks only modestly (AUC 0.63), and its yes/no guesses were less accurate than always guessing "done" (0.72 vs 0.83). Overall, 61% of demo suggestions were completed, but 83% in the last 18 days used for testing, which came after the stressful period. So the test days were easier than the training days, and always guessing "done" happened to work well there. The model becomes useful when trained on many people, as in the simulation.
- **The simulation's main results depend on its assumptions** (see above).

## Future work

**Testing with people**
- A two-week usability pilot with consenting participants (materials in `pilot/`).

**Grounding the hand-set values.** Task ratings and rule weights were set by the author based on Behavioral Activation principles. I would like to replace this with a more rigorous, standard approach:
- **Evidence for each rule.** Link every rule to a Behavioral Activation principle, for example "low energy → lighter tasks" to graded task assignment (Martell et al., 2010) and "low mood → enjoyable activities" to pleasant activity scheduling.
- **Standard energy values.** Rate the energy demand of physical tasks using MET values from the Compendium of Physical Activities (Ainsworth et al., 2011): under 3 METs as light, 3–6 as moderate, over 6 as vigorous.
- **Independent task ratings.** Ask several people to rate every task's difficulty, energy and social demand independently, use the average ratings, and report agreement between raters (intraclass correlation, ICC).
- **Sensitivity analysis.** Vary each rule weight (for example by ±50%) in the simulation and check whether the main findings still hold.
- **Learning from data.** Once real outcome data is available, learn the rule weights and task difficulty from what people actually complete.

**Grounding the simulation.** The synthetic data assumes how sleep, exercise, stress and completed activities affect mood. These effect sizes are plausible assumptions, not estimates from studies. I would like to base them on published daily-diary and ecological momentary assessment research, and test how sensitive the results are to each of them, as was done here for social avoidance.

**Better suggestions**
- **Pleasure and mastery ratings.** After a completed activity, ask how enjoyable it was and how much of a sense of accomplishment it gave (0–10), as in Behavioral Activation activity monitoring, so BASS learns which activities give each person pleasure or mastery.
- **Exploring as well as using what works.** Turn the personal completion rate into a contextual bandit (for example Thompson sampling), so BASS also tries areas it is unsure about, tested first in the simulation.
- **Combining people and individuals.** Models that combine what is learned from many people with each person's own history.

**Better mood analysis**
- **Separating "activity helps" from "good days are active days".** With more data and better methods, and eventually a micro-randomized design, estimate the effect of activities on next-day mood.
- **Population-level analysis.** With data from many people, use multilevel models to ask how strongly sleep or activity relates to mood on average, and how much this differs between people.
- **Lagged effects.** Look at how yesterday's sleep, activity or social contact relates to today's mood.
- Optional validated questionnaires with a proper safety protocol.

---

## References

- Ainsworth, B. E., Haskell, W. L., Herrmann, S. D., et al. (2011). 2011 Compendium of Physical Activities: A second update of codes and MET values. *Medicine & Science in Sports & Exercise, 43*(8), 1575–1581.
- Cornelissen, G. (2014). Cosinor-based rhythmometry. *Theoretical Biology and Medical Modelling, 11*, 16.
- Lejuez, C. W., Hopko, D. R., Acierno, R., Daughters, S. B., & Pagoto, S. L. (2011). Ten year revision of the brief behavioral activation treatment for depression: Revised treatment manual. *Behavior Modification, 35*(2), 111–161. https://doi.org/10.1177/0145445510390929
- Martell, C. R., Dimidjian, S., & Herman-Dunn, R. (2010). *Behavioral Activation for Depression: A Clinician's Guide*. Guilford Press.

## Author

**Bahar Pourvosoughi**, Computer Science Undergraduate, Islamic Azad University, Central Tehran Branch

MIT License
