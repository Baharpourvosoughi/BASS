# Pilot Study Protocol (draft)

A small, informal usability pilot of BASS. Its purpose is to learn whether people can use the app and which parts need improving. It is **not** a clinical trial and cannot show that BASS improves mood.

> **Ethics note.** An informal usability test with friends is usually fine for improving a student project. If the results will be published or used as research evidence, the study needs approval from a research ethics board (REB) first. Check with your university before collecting data you plan to report.

## Questions

1. Do people keep checking in for two weeks?
2. What share of suggestions do they complete, and in which areas?
3. How often are suggestions "too hard" or "not relevant"? Which ones?
4. Do people find the suggestions and the "Mood over time" page useful and understandable?

## Participants

- 5 to 10 adults who volunteer.
- Not currently in a mental-health crisis. BASS is not a treatment. Before joining, each person is asked directly whether they are in a crisis or need urgent help. If they are, they are not enrolled, and they are given the support resources from the consent form.
- Each person gets a participant code (P01, P02, ...). The list linking codes to names is kept by the researcher only, separate from the data, and deleted after the pilot.

## Procedure

| When | What |
|---|---|
| Day 0 | Read and sign the consent form. Install BASS (or open the dashboard). Do the first check-in together. |
| Days 1–14 | One check-in per day, ideally in the evening. Look at the suggestions. Answer earlier suggestions (done / not done / too hard / not relevant). |
| Day 7 | Short message from the researcher: any problems? |
| Day 14 | *My data → Export for a study*, enter the participant code, send the two files (the dashboard gives them as one .zip file). Fill in the end-of-study questionnaire. |

## Data

- The exported files contain no names, no dates (only day numbers) and no text of custom tasks.
- Files are stored in `pilot/data/` on the researcher's computer only.
- Summary: `python experiments/pilot_summary.py`.

## Safety

- If a participant's mood stays low for three days, BASS shows support resources.
- Participants are told they can stop at any time, without giving a reason.
- The researcher does not read participants' data during the study and is not a clinician; the consent form says so.

## What will be reported

Descriptive numbers only: check-ins per person, completion rates by area, how often suggestions were too hard or not relevant, and questionnaire answers, together with what will be changed in BASS as a result.
