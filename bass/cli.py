"""Terminal interface for BASS.

Run with:  python main.py
"""

import math

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from bass import config, db, privacy, safety, service, trends
from bass.task_catalog import ACTIVITY_TYPES, CATEGORIES, category_label

console = Console()
LEVEL = {1: "low", 2: "medium", 3: "high"}


# ---------------------------------------------------------------------------
# Small input helpers
# ---------------------------------------------------------------------------

def ask_number(prompt, low, high, number_type=int):
    """Keep asking until the user types a number between low and high."""
    while True:
        text = console.input(prompt).strip()
        try:
            value = number_type(text)
        except ValueError:
            console.print("[red]Please type a number.[/red]")
            continue
        if low <= value <= high:
            return value
        console.print(f"[red]Please enter a value between {low} and {high}.[/red]")


def ask_choice(prompt, options):
    """Keep asking until the user types one of `options` (case-insensitive)."""
    while True:
        answer = console.input(prompt).strip().lower()
        if answer in options:
            return answer
        console.print(f"[red]Please type one of: {', '.join(o or 'Enter' for o in options)}[/red]")


def show_support_if_needed(user_id):
    message = safety.support_message(db.get_logs(user_id))
    if message:
        lines = "\n".join(f"• {r}" for r in message["resources"])
        console.print(Panel(f"{message['text']}\n\n{lines}", title=message["title"], border_style="yellow"))


# ---------------------------------------------------------------------------
# 1. Daily check-in
# ---------------------------------------------------------------------------

def daily_check_in(user_id):
    console.print(Panel.fit("[bold]Daily check-in[/bold]\n[dim]There are no wrong answers.[/dim]",
                            border_style="blue"))
    if db.get_log(user_id):
        if ask_choice("You already checked in today. Replace today's answers? (y/n): ", ["y", "n"]) == "n":
            return

    console.print("[dim]Scale: 1 = very low, 10 = very high[/dim]\n")
    values = {
        "mood": ask_number("Mood today (1-10): ", 1, 10),
        "energy": ask_number("Energy (1-10): ", 1, 10),
        "stress": ask_number("Stress (1-10): ", 1, 10),
        "sleep_hours": ask_number("Hours of sleep last night (0-24): ", 0, 24, float),
        "social_interaction": ask_number("Contact with people today (1 = none, 5 = a lot): ", 1, 5),
        "exercise_minutes": ask_number("Minutes of physical activity today (0-300): ", 0, 300),
    }
    db.save_daily_log(user_id, values)
    console.print("\n[green]Saved. Thank you for checking in.[/green]")
    show_support_if_needed(user_id)


# ---------------------------------------------------------------------------
# 2. Today's suggestions
# ---------------------------------------------------------------------------

def todays_suggestions(user_id):
    if db.get_pending_recommendations(user_id):
        console.print("[yellow]You have earlier suggestions without an answer. Answering them "
                      "(menu option 3) helps BASS learn what works for you.[/yellow]\n")

    suggestions, log, model_status = service.todays_suggestions(user_id)
    if log is None:
        console.print("[yellow]Please do a check-in first (option 1).[/yellow]")
        return
    if log["log_date"] != db.today_str():
        console.print(f"[yellow]No check-in today, so these are based on {log['log_date']}.[/yellow]")

    table = Table(title="Suggestions for today", border_style="green")
    table.add_column("#", style="dim", width=3)
    table.add_column("Task", style="bold")
    table.add_column("Area", style="cyan")
    table.add_column("Time", justify="right")
    table.add_column("Why", style="dim")
    for i, s in enumerate(suggestions, 1):
        table.add_row(str(i), s.task["name"], category_label(s.task["category"]),
                      f"{s.task['duration_min']} min", s.reason)
    console.print(table)
    console.print(f"[dim]Completion model: {model_status}. "
                  "Come back later (option 3) to say how it went.[/dim]")


# ---------------------------------------------------------------------------
# 3. Answer earlier suggestions
# ---------------------------------------------------------------------------

ANSWER_KEYS = {"d": db.COMPLETED, "n": db.NOT_COMPLETED, "h": db.TOO_HARD, "r": db.NOT_RELEVANT}


def answer_suggestions(user_id):
    pending = db.get_pending_recommendations(user_id)
    if not pending:
        console.print("[green]No open suggestions. You're all caught up.[/green]")
        return

    console.print("For each suggestion type:  [bold]d[/bold] done   [bold]n[/bold] not done   "
                  "[bold]h[/bold] too hard   [bold]r[/bold] not relevant to me   [bold]Enter[/bold] skip for now\n")
    answered = 0
    for p in pending:
        prompt = f"[dim]{p['rec_date']}[/dim]  {p['name']}  [cyan]({category_label(p['category'])})[/cyan]: "
        key = ask_choice(prompt, ["d", "n", "h", "r", ""])
        if key:
            db.answer_recommendation(p["recommendation_id"], ANSWER_KEYS[key])
            answered += 1
    console.print(f"\n[green]Saved {answered} answer(s). Thank you.[/green]")


# ---------------------------------------------------------------------------
# 4. Mood over time
# ---------------------------------------------------------------------------

BARS = "▁▂▃▄▅▆▇█"


def sparkline(values):
    """Turn values on a 1-10 scale into a one-line bar chart; gaps become spaces."""
    out = []
    for v in values:
        if v is None or (isinstance(v, float) and math.isnan(v)):
            out.append(" ")
        else:
            out.append(BARS[round((min(max(v, 1), 10) - 1) / 9 * (len(BARS) - 1))])
    return "".join(out)


def mood_over_time(user_id):
    result = trends.analyse(db.get_logs(user_id), db.get_daily_completed_counts(user_id))
    if result is None:
        console.print(f"[yellow]This view needs at least {config.MIN_DAYS_FOR_TRENDS} check-ins. "
                      "Keep going and come back soon.[/yellow]")
        return

    o, table = result["overview"], result["table"]
    console.print(Panel.fit(f"[bold]Mood over time[/bold]\n[dim]{o['first_date']} to {o['last_date']}, "
                            f"{o['days']} check-ins[/dim]", border_style="magenta"))

    last = table.iloc[-60:]  # the terminal has room for about two months
    console.print(f"\nDaily mood       {sparkline(last['mood'].tolist())}")
    console.print(f"7-day average    [magenta]{sparkline(result['moving_average'].iloc[-60:].tolist())}[/magenta]")
    console.print(f"[dim]                 {last.index[0].date()} → {last.index[-1].date()}[/dim]\n")

    summary = Table(show_header=False, border_style="magenta")
    summary.add_column(style="bold")
    summary.add_column(justify="right")
    summary.add_row("Average mood", f"{o['mean']:.1f}")
    summary.add_row("Lowest / highest", f"{o['lowest']:.0f} / {o['highest']:.0f}")
    summary.add_row(f"Low-mood days (≤ {config.LOW_MOOD_THRESHOLD})", str(o["low_days"]))
    if result["trend"]:
        t = result["trend"]
        summary.add_row("Trend", f"{t['slope_per_week']:+.2f} per week ({t['direction']})")
    if result["periods"]:
        p = result["periods"]
        summary.add_row(f"Last {p['period_days']} days vs the {p['period_days']} before",
                        f"{p['recent_mean']:.1f} vs {p['earlier_mean']:.1f}")
    if result["activity"]:
        a = result["activity"]
        summary.add_row("Next-day mood after an active / inactive day",
                        f"{a['after_active']:.1f} / {a['after_inactive']:.1f}")
        summary.add_row("Mood on the active / inactive days themselves",
                        f"{a['on_active']:.1f} / {a['on_inactive']:.1f}")
    console.print(summary)

    days = "   ".join(f"{d} {v:.1f}" if v is not None else f"{d} -" for d, v in result["weekdays"].items())
    console.print(f"\n[bold]By weekday:[/bold] {days}")
    rhythm = result["rhythm"]
    if rhythm:
        verdict = "clear" if rhythm["clear"] else "no clear weekly rhythm yet"
        console.print(f"[bold]Weekly rhythm (cosinor):[/bold] highest around {rhythm['peak_day']}, lowest around "
                      f"{rhythm['low_day']}, {rhythm['swing']:.1f} points apart [dim]({verdict})[/dim]")

    recovery = result["recovery"]
    if recovery:
        if recovery["enough"]:
            usual = "next day" if recovery["usual_days"] <= 1 else f"{recovery['usual_days']:g} days"
            console.print(f"[bold]Bouncing back:[/bold] {recovery['dips']} dips below your average; usually back "
                          f"to average within {usual}, longest {recovery['longest_days']} days")
        else:
            console.print(f"[bold]Bouncing back:[/bold] [dim]only {recovery['dips']} finished dip(s) so far; "
                          f"need {config.MIN_DIPS_FOR_RECOVERY} to describe a usual recovery time[/dim]")

    if result["correlations"]:
        corr = Table(title="What goes with your mood (same day)", border_style="cyan",
                     caption="Spearman correlation, from -1 to +1. Shown as a finding when it is at least 0.3 either way.")
        corr.add_column("Factor", style="bold")
        corr.add_column("r", justify="right")
        corr.add_column("", width=12)
        for c in result["correlations"]:
            bar = ("[green]" if c["r"] > 0 else "[red]") + "█" * round(abs(c["r"]) * 10) + "[/]"
            corr.add_row(c["label"], f"{c['r']:+.2f}", bar)
        console.print(corr)

    console.print("\n[bold]In short:[/bold]")
    for sentence in trends.plain_summary(result):
        console.print(f"  • {sentence}")
    console.print("\n[dim]These are patterns in your own data, not causes or a diagnosis.[/dim]")
    show_support_if_needed(user_id)


# ---------------------------------------------------------------------------
# 5. My tasks
# ---------------------------------------------------------------------------

def list_tasks(include_hidden):
    tasks = db.get_tasks(include_hidden=include_hidden)
    for key, meta in CATEGORIES.items():
        items = [t for t in tasks if t["category"] == key]
        if not items:
            continue
        table = Table(title=f"{meta['label']}  [dim]{meta['description']}[/dim]", title_justify="left",
                      border_style="cyan")
        for col in ("ID", "Task", "Effort", "Energy", "Social", "Time", ""):
            table.add_column(col)
        for t in items:
            note = "hidden" if t["is_hidden"] else ("my task" if t["source"] == "custom" else "")
            table.add_row(str(t["task_id"]), t["name"], LEVEL[t["difficulty"]], LEVEL[t["energy_required"]],
                          LEVEL[t["social_level"]], f"{t['duration_min']} min", note)
        console.print(table)


def add_task():
    name = console.input("Task (a short, concrete action): ").strip()
    if not name:
        return
    keys = list(CATEGORIES)
    for i, key in enumerate(keys, 1):
        console.print(f"  {i}. {CATEGORIES[key]['label']}")
    category = keys[ask_number("Area: ", 1, len(keys)) - 1]
    difficulty = ask_number("Effort to start (1 low, 2 medium, 3 high): ", 1, 3)
    energy = ask_number("Energy needed (1 low, 2 medium, 3 high): ", 1, 3)
    social = ask_number("Involves people (1 alone, 2 a little, 3 in person or a call): ", 1, 3)
    duration = ask_number("Minutes needed: ", 1, 600)
    kind = ACTIVITY_TYPES[ask_number("Mainly (1 enjoyable, 2 a sense of accomplishment, 3 both): ", 1, 3) - 1]
    db.add_custom_task(name, category, difficulty, energy, social, duration, kind)
    console.print(f"[green]Added “{name}”.[/green]")


def my_tasks(user_id):
    while True:
        console.print("\n[bold]My tasks[/bold]   1. Browse   2. Add my own   3. Hide a task   "
                      "4. Show a hidden task   5. Delete one of my tasks   6. Back")
        choice = ask_number("Choice: ", 1, 6)
        if choice == 1:
            list_tasks(include_hidden=True)
        elif choice == 2:
            add_task()
        elif choice in (3, 4):
            task_id = ask_number("Task ID (see Browse): ", 1, 10**6)
            if db.set_task_hidden(task_id, hidden=(choice == 3)):
                console.print("[green]Done.[/green]")
            else:
                console.print("[red]There is no task with that ID.[/red]")
        elif choice == 5:
            if db.delete_custom_task(ask_number("Task ID of your own task: ", 1, 10**6)):
                console.print("[green]Deleted.[/green]")
            else:
                console.print("[red]No task of yours has that ID (library tasks can only be hidden).[/red]")
        else:
            return


# ---------------------------------------------------------------------------
# 6. My data and privacy
# ---------------------------------------------------------------------------

def my_data(user_id):
    console.print(Panel("Your data is stored only on this computer:\n"
                        f"[dim]{config.db_path()}[/dim]\nBASS never sends anything over the internet.",
                        title="My data and privacy", border_style="blue"))
    console.print("1. Export my data (CSV)   2. Export for a study (coded, no names or dates)   "
                  "3. Delete all my data   4. Back")
    choice = ask_number("Choice: ", 1, 4)
    if choice == 1:
        files = privacy.export_my_data(user_id)
        console.print(f"[green]Saved to {files[0].parent}[/green]")
    elif choice == 2:
        code = console.input("Participant code given by the researcher (e.g. P07): ")
        try:
            files = privacy.export_for_study(user_id, code)
            console.print("[green]Saved:[/green] " + ", ".join(f.name for f in files) +
                          f"\n[dim]in {files[0].parent}. Please send these two files to the researcher.[/dim]")
        except ValueError as error:
            console.print(f"[red]{error}[/red]")
    elif choice == 3:
        if console.input("Type DELETE to remove all check-ins, suggestions and your own tasks: ") == "DELETE":
            privacy.delete_all_my_data(user_id)
            console.print("[green]All your data has been deleted.[/green]")
        else:
            console.print("Nothing was deleted.")


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

MENU = [
    ("Daily check-in", daily_check_in),
    ("Today's suggestions", todays_suggestions),
    ("Answer earlier suggestions", answer_suggestions),
    ("Mood over time", mood_over_time),
    ("My tasks", my_tasks),
    ("My data and privacy", my_data),
]


def main():
    db.init_db()
    user_id = db.get_default_user_id()
    console.print(Panel.fit(
        "[bold cyan]BASS · Behavioral Activation Support System[/bold cyan]\n"
        "[dim]A research prototype. Not a medical device or a replacement for professional care.[/dim]",
        border_style="cyan"))
    show_support_if_needed(user_id)

    while True:
        console.print()
        for number, (label, _) in enumerate(MENU, 1):
            console.print(f"  [bold]{number}.[/bold] {label}")
        console.print(f"  [bold]{len(MENU) + 1}.[/bold] Exit")
        choice = ask_number("\nChoice: ", 1, len(MENU) + 1)
        if choice == len(MENU) + 1:
            console.print("[dim]Take care. See you tomorrow.[/dim]")
            return
        MENU[choice - 1][1](user_id)
