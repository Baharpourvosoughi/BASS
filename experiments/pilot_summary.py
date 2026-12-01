"""Summarise the coded files from a small pilot study.

Each participant uses BASS for two weeks and then creates two files with
"My data -> Export for a study":
    study_<CODE>_checkins.csv
    study_<CODE>_suggestions.csv
Put all of them in one folder (default: pilot/data/) and run:

    python experiments/pilot_summary.py
    python experiments/pilot_summary.py --folder path/to/files

The summary describes how people used the app. With a handful of people and
no comparison group it cannot show that BASS works; it shows whether people
used it, which suggestions they did, and where the app needs to improve.
"""

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from bass.task_catalog import category_label  # noqa: E402


def load(folder):
    check_ins = [pd.read_csv(f) for f in sorted(folder.glob("study_*_checkins.csv"))]
    suggestions = [pd.read_csv(f) for f in sorted(folder.glob("study_*_suggestions.csv"))]
    if not check_ins:
        return None, None
    return (pd.concat(check_ins, ignore_index=True),
            pd.concat(suggestions, ignore_index=True) if suggestions else pd.DataFrame())


def per_participant(check_ins, suggestions):
    rows = []
    for code, c in check_ins.groupby("participant"):
        s = suggestions[suggestions["participant"] == code] if not suggestions.empty else pd.DataFrame()
        first_week = c[c["day"] < 7]["mood"].mean()
        last_week = c[c["day"] >= c["day"].max() - 6]["mood"].mean()
        rows.append({
            "participant": code,
            "check-ins": len(c),
            "days in study": int(c["day"].max()) + 1,
            "answered suggestions": len(s),
            "completed": (s["status"] == "completed").mean() if len(s) else None,
            "too hard": (s["status"] == "too_hard").mean() if len(s) else None,
            "not relevant": (s["status"] == "not_relevant").mean() if len(s) else None,
            "mood first week": first_week,
            "mood last week": last_week,
        })
    return pd.DataFrame(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=ROOT / "pilot" / "data")
    args = parser.parse_args()

    check_ins, suggestions = load(args.folder)
    if check_ins is None:
        print(f"No study files found in {args.folder}")
        return

    table = per_participant(check_ins, suggestions)
    pd.set_option("display.width", 160)
    print(f"Participants: {len(table)}\n")
    print(table.round(2).to_string(index=False))

    print("\nAcross everyone:")
    print(f"  check-ins per participant: {table['check-ins'].mean():.1f} on average")
    if not suggestions.empty:
        print(f"  suggestions completed:     {(suggestions['status'] == 'completed').mean():.0%}")
        by_area = (suggestions.assign(done=suggestions["status"] == "completed")
                   .groupby("category")["done"].agg(["mean", "count"]).sort_values("mean", ascending=False))
        print("\n  Completion by area:")
        for area, row in by_area.iterrows():
            print(f"    {category_label(area):<24} {row['mean']:.0%}  ({int(row['count'])} suggestions)")
        print("\n  Note: mood in the first and last week is described, not compared statistically; "
              "a pilot this small cannot show cause and effect.")

    out = ROOT / "results" / "pilot_summary.csv"
    out.parent.mkdir(exist_ok=True)
    table.to_csv(out, index=False)
    print(f"\nSaved {out}")


if __name__ == "__main__":
    main()
