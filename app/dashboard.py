"""BASS web dashboard.

Run with:   streamlit run app/dashboard.py
Demo data:  BASS_DB_PATH=data/demo.db streamlit run app/dashboard.py

The dashboard runs on your own computer (http://localhost:8501) and uses the
same database and the same functions as the terminal app.

Online demo: when the BASS_ONLINE_DEMO setting is "true" (see bass/online_demo.py),
every visitor gets a private, temporary copy of the demo data instead.
"""

import io
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import altair as alt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from bass import config, db, online_demo, privacy, safety, service, trends  # noqa: E402
from bass.task_catalog import ACTIVITY_TYPES, CATEGORIES, category_label  # noqa: E402

BLUE, GREY, ORANGE = "#257de0", "#a3a3a3", "#f47230"
LEVEL = {1: "low", 2: "medium", 3: "high"}
ANSWER_LABELS = {
    "": "— answer later —",
    db.COMPLETED: "Done",
    db.NOT_COMPLETED: "Not done",
    db.TOO_HARD: "Too hard",
    db.NOT_RELEVANT: "Not relevant to me",
}

st.set_page_config(page_title="BASS", page_icon="🌱", layout="wide")

ONLINE_DEMO = online_demo.is_on()


@st.cache_resource(show_spinner="Preparing the demo data (only the first time)...")
def demo_template():
    """Built once while the app runs, then shared as the starting point for every visitor."""
    return online_demo.build_template()


if ONLINE_DEMO:
    online_demo.use_temporary_models_folder()
    # One private copy per visitor (per browser tab), kept for this session only.
    if "visitor_db" not in st.session_state:
        st.session_state["visitor_db"] = str(online_demo.new_visitor_copy(demo_template()))
    DB = Path(st.session_state["visitor_db"])
    EXPORTS = online_demo.export_folder(DB)
else:
    DB = config.db_path()
    EXPORTS = None   # the default exports/ folder

db.init_db(DB)
USER_ID = db.get_default_user_id(DB)


def zip_download(label, files, zip_name):
    """One download button for several files, packed into a single .zip file.

    (Several separate download buttons do not work well: clicking the first one
    reloads the page and the others disappear.)
    """
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for f in files:
            archive.write(f, arcname=f.name)
    st.download_button(label, buffer.getvalue(), file_name=zip_name, mime="application/zip")


def support_box():
    """Show support resources if mood has been low for several days in a row."""
    message = safety.support_message(db.get_logs(USER_ID, path=DB))
    if message:
        st.warning(f"**{message['title']}**\n\n{message['text']}\n\n" +
                   "\n".join(f"- {r}" for r in message["resources"]))


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

def page_check_in():
    st.header("Daily check-in")
    st.caption("There are no wrong answers. 1 = very low, 10 = very high.")
    today = db.get_log(USER_ID, path=DB) or {}
    if today:
        st.info("You already checked in today. Saving again will replace today's answers.")

    with st.form("check_in"):
        left, right = st.columns(2)
        with left:
            mood = st.slider("Mood", 1, 10, int(today.get("mood", 5)))
            energy = st.slider("Energy", 1, 10, int(today.get("energy", 5)))
            stress = st.slider("Stress", 1, 10, int(today.get("stress", 5)))
        with right:
            sleep = st.number_input("Hours of sleep last night", 0.0, 24.0, float(today.get("sleep_hours", 7.0)), 0.5)
            social = st.slider("Contact with people today (1 = none, 5 = a lot)", 1, 5,
                               int(today.get("social_interaction", 3)))
            exercise = st.number_input("Minutes of physical activity", 0, 300, int(today.get("exercise_minutes", 0)), 5)
        if st.form_submit_button("Save check-in", type="primary"):
            db.save_daily_log(USER_ID, {"mood": mood, "energy": energy, "stress": stress, "sleep_hours": sleep,
                                        "social_interaction": social, "exercise_minutes": exercise}, path=DB)
            st.success("Saved. Thank you for checking in.")
    support_box()


def page_suggestions():
    st.header("Today's suggestions")
    suggestions, log, model_status = service.todays_suggestions(USER_ID, path=DB)
    if log is None:
        st.warning("Please do a check-in first.")
    else:
        if log["log_date"] != db.today_str():
            st.info(f"No check-in today, so these are based on {log['log_date']}.")
        columns = st.columns(len(suggestions) or 1)
        for column, s in zip(columns, suggestions):
            with column.container(border=True):
                st.caption(category_label(s.task["category"]).upper())
                st.subheader(s.task["name"])
                st.write(f"⏱ {s.task['duration_min']} min · effort {LEVEL[s.task['difficulty']]}")
                st.write(f"*Why:* {s.reason}")
                with st.expander("How was this chosen?"):
                    st.write({name: value for name, value in s.parts.items()} | {"total score": round(s.score, 2)})
        st.caption(f"Completion model: {model_status}.")

    st.divider()
    st.subheader("How did it go?")
    pending = db.get_pending_recommendations(USER_ID, path=DB)
    if not pending:
        st.write("No open suggestions. You're all caught up.")
        return
    st.caption("Your answers, including “not done”, help BASS learn what works for you.")
    with st.form("answers"):
        choices = {}
        for p in pending:
            choices[p["recommendation_id"]] = st.selectbox(
                f"{p['rec_date']} · {p['name']} ({category_label(p['category'])})",
                list(ANSWER_LABELS), format_func=ANSWER_LABELS.get, key=f"answer_{p['recommendation_id']}")
        if st.form_submit_button("Save answers", type="primary"):
            saved = 0
            for rec_id, status in choices.items():
                if status:
                    db.answer_recommendation(rec_id, status, path=DB)
                    saved += 1
            st.success(f"Saved {saved} answer(s).")
            st.rerun()


def page_mood():
    st.header("Mood over time")
    result = trends.analyse(db.get_logs(USER_ID, path=DB), db.get_daily_completed_counts(USER_ID, path=DB))
    if result is None:
        st.info(f"This page needs at least {config.MIN_DAYS_FOR_TRENDS} check-ins. Keep going!")
        return
    support_box()

    o, t, p, a = result["overview"], result["trend"], result["periods"], result["activity"]
    cols = st.columns(4)
    cols[0].metric("Average mood", f"{o['mean']:.1f}")
    cols[1].metric("Trend per week", f"{t['slope_per_week']:+.2f}")
    cols[1].caption(t["direction"])
    if p:
        cols[2].metric(f"Last {p['period_days']} days", f"{p['recent_mean']:.1f}",
                       f"{p['difference']:+.1f} vs the {p['period_days']} before")
    if a:
        cols[3].metric("Next-day mood after an active day", f"{a['after_active']:.1f}",
                       f"{a['difference']:+.1f} vs after an inactive day")
        cols[3].caption(f"Mood on the active days themselves: {a['on_active']:.1f} "
                        f"(inactive days: {a['on_inactive']:.1f})")

    # Daily mood (dots), 7-day average (line) and the straight trend line.
    daily = result["table"]["mood"].rename("value").reset_index()
    average = result["moving_average"].rename("value").reset_index()
    trend_line = pd.DataFrame({"date": [daily["date"].min(), daily["date"].max()],
                               "value": [t["line_start"], t["line_end"]]})
    base = alt.Chart().encode(x=alt.X("date:T", title=None))
    chart = alt.layer(
        base.mark_circle(size=40, color=GREY).encode(
            y=alt.Y("value:Q", title="Mood (1-10)", scale=alt.Scale(domain=[1, 10])),
            tooltip=[alt.Tooltip("date:T"), alt.Tooltip("value:Q", title="mood")]).properties(data=daily),
        base.mark_line(color=BLUE, strokeWidth=2.5).encode(y="value:Q").properties(data=average),
        base.mark_line(color=ORANGE, strokeDash=[6, 4], strokeWidth=1.5).encode(y="value:Q").properties(data=trend_line),
    ).properties(height=320)
    st.altair_chart(chart, width="stretch")
    st.caption("Grey dots: daily mood · Blue: 7-day average · Orange dashed: overall trend line")

    left, right = st.columns(2)
    with left:
        st.subheader("By weekday")
        rhythm = result["rhythm"]
        week = pd.DataFrame({"day": list(result["weekdays"]), "mood": list(result["weekdays"].values())})
        day_axis = alt.X("day:N", sort=list(result["weekdays"]), title=None)
        bars = alt.Chart(week).mark_bar(color=BLUE, cornerRadiusEnd=4).encode(
            x=day_axis, y=alt.Y("mood:Q", title="Average mood", scale=alt.Scale(domain=[0, 10])),
            tooltip=["day", alt.Tooltip("mood:Q", format=".1f", title="average mood")])
        layers = [bars]
        if rhythm:
            wave = pd.DataFrame({"day": list(rhythm["wave"]), "mood": list(rhythm["wave"].values())})
            layers.append(alt.Chart(wave).mark_line(color=ORANGE, strokeWidth=2.5, point=alt.OverlayMarkDef(color=ORANGE, size=40)).encode(
                x=day_axis, y="mood:Q", tooltip=["day", alt.Tooltip("mood:Q", format=".1f", title="weekly wave")]))
        st.altair_chart(alt.layer(*layers).properties(height=240), width="stretch")
        if rhythm and rhythm["clear"]:
            st.caption(f"Blue: average mood per weekday · Orange: fitted weekly wave (cosinor). Highest around "
                       f"{rhythm['peak_day']}, lowest around {rhythm['low_day']}, {rhythm['swing']:.1f} points apart.")
        elif rhythm:
            st.caption("Blue: average mood per weekday · Orange: fitted weekly wave (cosinor). "
                       "No clear weekly rhythm yet.")
        else:
            st.caption(f"The weekly wave needs at least {config.MIN_DAYS_FOR_RHYTHM} check-ins.")
    with right:
        st.subheader("What goes with your mood")
        st.caption("Spearman correlation on the same day, from -1 to +1. ±0.3 or more is shown as a finding.")
        corr = pd.DataFrame(result["correlations"])
        if not corr.empty:
            st.altair_chart(alt.Chart(corr).mark_bar(cornerRadiusEnd=4).encode(
                x=alt.X("r:Q", scale=alt.Scale(domain=[-1, 1]), title="correlation with mood"),
                y=alt.Y("label:N", sort="-x", title=None),
                color=alt.condition("datum.r > 0", alt.value(BLUE), alt.value(ORANGE)),
                tooltip=["label", alt.Tooltip("r:Q", format="+.2f"), "days"]).properties(height=240),
                width="stretch")

    st.subheader("Bouncing back")
    recovery = result["recovery"]
    st.caption(f"A dip is a day at least {config.DIP_BELOW_AVERAGE:g} point below your own average mood. "
               "Bouncing back counts the days until your mood is back to that average.")
    if recovery and recovery["enough"]:
        c1, c2, c3 = st.columns(3)
        c1.metric("Dips", recovery["dips"])
        usual = recovery["usual_days"]
        c2.metric("Usually back to average within", f"{usual:g} day" + ("" if usual == 1 else "s"))
        c3.metric("Longest dip", f"{recovery['longest_days']} days")
        if recovery["skipped"]:
            st.caption(f"{recovery['skipped']} dip(s) left out because a check-in was missing before mood recovered.")
    elif recovery:
        st.write(f"Only {recovery['dips']} finished dip(s) so far; at least {config.MIN_DIPS_FOR_RECOVERY} "
                 "are needed to describe a usual recovery time.")

    st.subheader("In short")
    for sentence in trends.plain_summary(result):
        st.write(f"- {sentence}")
    st.caption("These are patterns in your own data, not causes or a diagnosis.")


def page_tasks():
    st.header("My tasks")
    st.caption("Untick “Use” to hide a task from suggestions. Tasks you add are marked “mine”.")
    tasks = pd.DataFrame(db.get_tasks(include_hidden=True, path=DB))
    tasks["Use"] = tasks["is_hidden"] == 0
    tasks["Area"] = tasks["category"].map(category_label)
    tasks["Mine"] = tasks["source"] == "custom"
    for column in ("difficulty", "energy_required", "social_level"):
        tasks[column] = tasks[column].map(LEVEL)

    for key, meta in CATEGORIES.items():
        subset = tasks[tasks["category"] == key]
        if subset.empty:
            continue
        with st.expander(f"{meta['label']} ({len(subset)}) · {meta['description']}"):
            edited = st.data_editor(
                subset[["Use", "name", "difficulty", "energy_required", "social_level", "duration_min", "Mine"]],
                column_config={"name": "Task", "difficulty": "Effort", "energy_required": "Energy",
                               "social_level": "Social", "duration_min": "Minutes"},
                disabled=["name", "difficulty", "energy_required", "social_level", "duration_min", "Mine"],
                hide_index=True, width="stretch", key=f"tasks_{key}")
            for task_id, use in zip(subset["task_id"], edited["Use"]):
                if use == bool(subset.loc[subset["task_id"] == task_id, "is_hidden"].iloc[0]):
                    db.set_task_hidden(int(task_id), hidden=not use, path=DB)

    st.subheader("Add my own task")
    with st.form("add_task", clear_on_submit=True):
        name = st.text_input("Task (a short, concrete action)")
        left, right = st.columns(2)
        category = left.selectbox("Area", list(CATEGORIES), format_func=category_label)
        kind = right.selectbox("Mainly", ACTIVITY_TYPES,
                               format_func={"pleasure": "enjoyable", "mastery": "a sense of accomplishment",
                                            "both": "both"}.get)
        a, b, c, d = st.columns(4)
        difficulty = a.select_slider("Effort", [1, 2, 3], 1, format_func=LEVEL.get)
        energy = b.select_slider("Energy", [1, 2, 3], 1, format_func=LEVEL.get)
        social = c.select_slider("People", [1, 2, 3], 1, format_func={1: "alone", 2: "a little", 3: "in person"}.get)
        minutes = d.number_input("Minutes", 1, 600, 10)
        if st.form_submit_button("Add task", type="primary") and name.strip():
            db.add_custom_task(name, category, difficulty, energy, social, minutes, kind, path=DB)
            st.success(f"Added “{name.strip()}”.")
            st.rerun()

    mine = tasks[tasks["Mine"]]
    if not mine.empty:
        st.subheader("Delete one of my tasks")
        task_id = st.selectbox("Task", mine["task_id"], format_func=lambda i: mine.set_index("task_id").loc[i, "name"])
        if st.button("Delete"):
            db.delete_custom_task(int(task_id), path=DB)
            st.rerun()


def page_data():
    st.header("My data and privacy")
    if ONLINE_DEMO:
        st.write("This is the **online demo**. You are working on your own temporary copy of synthetic demo "
                 "data. Other visitors cannot see it, and it is deleted after a few hours. Reloading the page "
                 "starts again from the original demo data.")
        st.write("When BASS is installed on your own computer, everything is stored **only on that "
                 "computer** and never sent over the internet.")
    else:
        st.write("Everything you enter is stored **only on this computer**, in this file:")
        st.code(str(DB))
        st.write("BASS never sends your data over the internet.")

    st.subheader("Export my data")
    if st.button("Export to CSV files"):
        files = privacy.export_my_data(USER_ID, folder=EXPORTS, path=DB)
        st.success(f"Saved to {files[0].parent}")
        zip_download("Download all files (.zip)", files, f"{files[0].parent.name}.zip")

    st.subheader("Export for a study")
    st.caption("Only if you are taking part in a study. The files contain no names, no dates and no "
               "text of your own tasks; just numbers and your participant code.")
    code = st.text_input("Participant code (given by the researcher, e.g. P07)")
    if st.button("Create study files"):
        try:
            files = privacy.export_for_study(USER_ID, code, folder=EXPORTS, path=DB)
            st.success(f"Saved to {files[0].parent}")
            zip_download("Download study files (.zip)", files, f"{files[0].stem.rsplit('_', 1)[0]}.zip")
        except ValueError as error:
            st.error(str(error))

    st.subheader("Delete all my data")
    if ONLINE_DEMO:
        st.caption("In the demo this only deletes your own copy; reload the page to get the demo data back.")
    confirm = st.text_input("Type DELETE to remove all check-ins, suggestions and your own tasks")
    if st.button("Delete everything", type="secondary", disabled=confirm != "DELETE"):
        privacy.delete_all_my_data(USER_ID, path=DB)
        st.success("All your data has been deleted.")


# ---------------------------------------------------------------------------
# Layout
# ---------------------------------------------------------------------------

PAGES = {
    "Daily check-in": page_check_in,
    "Suggestions": page_suggestions,
    "Mood over time": page_mood,
    "My tasks": page_tasks,
    "My data": page_data,
}

with st.sidebar:
    st.title("🌱 BASS")
    st.caption("Behavioral Activation Support System")
    page = st.radio("Go to", list(PAGES), label_visibility="collapsed")
    st.divider()
    st.caption("A research prototype. Not a medical device or a replacement for professional care.")

if ONLINE_DEMO:
    st.info("**Online demo with synthetic data.** Please don't enter real personal information. "
            "Everything here is a private, temporary copy: try anything you like, and reload the page "
            "to start again.", icon="🧪")

PAGES[page]()
