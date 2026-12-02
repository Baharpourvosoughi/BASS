# BASS: Context-Aware Activity Suggestions for Behavioral Activation

**Technical report** · Bahar Pourvosoughi · Islamic Azad University, Central Tehran Branch · December 2026

## 1. Motivation

Behavioral Activation (BA) helps people with low mood by scheduling small, meaningful activities that bring enjoyment ("pleasure") or a sense of accomplishment ("mastery"). In practice, the activities that would help most are often the ones a person cannot manage that day. Most task apps ignore the person's state. BASS explores a simple question:

> Can daily self-reports and a person's own history be used to suggest activities that are both helpful and realistic to complete?

## 2. System

BASS is a local application (terminal and web dashboard) with five parts.

**Daily check-in.** Mood, energy and stress (1–10), hours of sleep, contact with people (1–5) and minutes of physical activity. One check-in per day.

**Task library.** 72 short, concrete activities, written for this prototype, in nine areas of life adapted from the life areas of the revised Brief Behavioral Activation Treatment for Depression (Lejuez et al., 2011): physical activity, self-care, home, social connection, study and work, hobbies, mind and emotions, nature, and values. Each task is rated for difficulty, energy and social demand (1–3), duration, and pleasure/mastery. Users can add or hide tasks.

**Suggestion engine.** Each task receives a transparent additive score:

- *rule points* that match the task to today's state (e.g. low energy → +3 for low-energy tasks; high stress → +3 for calming areas);
- a *variety bonus* (+1) for areas not suggested in the past week;
- *preference points*, 4 × (r − 0.5), where r = (completed + 2)/(answered + 4) is the person's completion rate in that area, starting at 50% and moving toward the observed rate as answers come in;
- optional *model points*, 3 × p, where p is a logistic-regression estimate of completion probability;
- a *feedback penalty* for tasks marked "too hard" (−1) or "not relevant" (−2), capped at −4.

The three best tasks are chosen with at most one per area and at most one demanding task. Each suggestion shows a one-line reason and, in the dashboard, the score broken into parts.

**Outcome logging.** Every suggestion shown is stored, together with the date of the check-in it was based on, and later answered as done, not done, too hard, or not relevant. This makes both successes and failures available for learning.

**Mood over time.** A 7-day moving average, a least-squares weekly trend, the last 14 days vs the previous 14, weekday averages, a weekly rhythm estimated by cosinor analysis (a 7-day wave fitted by least squares, a standard method in chronobiology; Cornelissen, 2014), a recovery time (days until mood returns to the person's own average after a dip of at least 1 point below it), Spearman correlations between mood and same-day factors (|r| ≥ 0.3 reported), and average next-day mood after days with vs without a completed activity. Next to the last one, BASS shows mood on the active and inactive days themselves, so the user can see when active days were already better days. Results are phrased as patterns in the person's own data.

**Safety and privacy.** Three consecutive days with mood ≤ 4 trigger a message with support resources. Data never leaves the computer, and the dashboard only accepts connections from the same computer. In the public online demo, every visitor works on a private, temporary copy of synthetic demo data. Users can export to CSV, create a coded study export (no names, dates or custom text; identified only by a participant code), or delete everything.

## 3. Evaluation

### 3.1 Simulation

150 synthetic people were generated, each with hidden traits: preferences for each area, social avoidance, general motivation, and an "activation effect" (next-day mood gain per completed activity). Completion followed a known logistic model of daily state, task attributes and personal preferences. Each person lived the same 60 days under four policies, so comparisons are paired.

| Policy | Completion rate | Top-area share | Mood, last 14 days |
|---|---|---|---|
| Random | 0.67 | 0.17 | 6.47 |
| Rules only | 0.65 | 0.24 | 6.45 |
| BASS (rules + preferences + variety) | 0.69 | 0.28 | 6.52 |
| BASS + model (trained on 150 *other* people) | 0.75 | 0.27 | 6.61 |

Per-person differences in completion rate (mean, 95% interval):

| Comparison | Difference | Higher for |
|---|---|---|
| Rules only − Random | −0.022 (−0.031 to −0.012) | 52/150 |
| BASS − Rules only | +0.039 (+0.033 to +0.045) | 126/150 |
| BASS + model − BASS | +0.061 (+0.055 to +0.068) | 139/150 |
| BASS + model − Random | +0.079 (+0.069 to +0.088) | 138/150 |

Mood in the last two weeks was 0.14 points higher with BASS + model than with Random (+0.11 to +0.17): consistent but small.

**Checking one assumption.** Re-running the study with no social avoidance left the order of BASS and BASS + model unchanged, but the gap between *Rules only* and *Random* almost disappeared (−0.005, −0.013 to +0.004). The rules-vs-random result therefore depends on the assumption that people find social tasks harder.

### 3.2 Demo data

The demo covers 90 fixed days of synthetic single-user data with a planted stressful period and a planted next-day effect of +0.35 mood per completed activity. The mood view placed the hardest week inside the planted period. Recovery time found 10 dips, usually ending within 2 days; the longest (18 days) began on the first day of the planted period. The weekly rhythm peaked on Sunday and was lowest on Thursday (1.6 points apart), matching the weekend boost in the demo's mood formula. Next-day mood was higher after active days (6.5 vs 5.1), but mood on the active days themselves was also higher (6.4 vs 4.9), and only 12 days were inactive. The simple comparison therefore overstates the planted effect, mostly because active days were already better days.

A completion model trained on this one person's first 72 days and tested on the last 18 ranked tasks only modestly (AUC 0.63), and its yes/no accuracy (0.72) was below always predicting "done" (0.83). Overall 61% of demo suggestions were completed, but 83% in the test days, which came after the stressful period; the test days were easier than the training days.

## 4. Discussion

**Helpful vs realistic.** When people avoid social tasks, state-based rules alone lowered completion below random suggestions. The rules favour activities that would help (social contact when isolated, movement when inactive), and these are harder to do. This is the central tension of BA, and it suggests that rules must be balanced by evidence about what the person actually does. The simulation also shows that this finding depends on how much people avoid such tasks, which real data will have to show.

**Learning from the person and from others.** Personal completion rates recovered completion above random; a simple model trained on other people added the largest gain, even for people it had never seen. In the simulation, people's true behaviour follows the same kind of formula as the model, which favours the model. One person's data alone was too little for a useful model, which argues for approaches that combine information from many people with each person's own history.

**Personalisation narrows choices.** Learning shifted suggestions toward preferred areas (top-area share 0.27–0.28 vs 0.17). BA values a range of activities, so the one-per-area rule and variety bonus are deliberate counterweights; how to balance them is an open design question.

**Simple comparisons can mislead.** The demo shows that "mood after active days" mixes the effect of the activity with the fact that people are more active on better days. Showing same-day mood next to it is a simple first step; separating the two properly needs more data and better methods.

## 5. Limitations and next steps

All evidence so far is synthetic, and the simulation's behaviour follows rules chosen by the author. Rule thresholds, weights and task ratings are hand-set. Inputs are self-reports, and all mood findings are associations. People may skip check-ins on their worst days, which would make mood look better than it was.

Next steps:

- a two-week usability pilot (protocol, consent form and questionnaire are prepared, pending ethics guidance);
- asking several people to rate the tasks' difficulty, energy and social demand, instead of relying on the author's ratings;
- testing more of the simulation's assumptions in the same way as social avoidance;
- grounding the rules in the BA literature and physical-activity tasks in standard MET values (Ainsworth et al., 2011), and testing the sensitivity of the results to each weight;
- learning rule weights from logged outcomes;
- asking for pleasure and mastery ratings after completed activities, as in BA activity monitoring;
- a contextual bandit (e.g. Thompson sampling) so that suggestions also explore uncertain areas;
- models that combine information from many people with each person's own history.

## References

Ainsworth, B. E., Haskell, W. L., Herrmann, S. D., et al. (2011). 2011 Compendium of Physical Activities: A second update of codes and MET values. *Medicine & Science in Sports & Exercise, 43*(8), 1575–1581.

Cornelissen, G. (2014). Cosinor-based rhythmometry. *Theoretical Biology and Medical Modelling, 11*, 16.

Lejuez, C. W., Hopko, D. R., Acierno, R., Daughters, S. B., & Pagoto, S. L. (2011). Ten year revision of the brief behavioral activation treatment for depression: Revised treatment manual. *Behavior Modification, 35*(2), 111–161. https://doi.org/10.1177/0145445510390929
