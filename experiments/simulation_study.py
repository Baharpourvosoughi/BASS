"""Compare four ways of choosing suggestions on 150 made-up people.

See bass/simulation.py for how the people are made and what each policy does.

For each policy we report the average over people, with a 95% interval
(average ± 1.96 × standard error). Because every person lived the same days
under every policy, we also count for how many people one policy beat another.

Measures:
  completion rate      share of suggestions the person completed
  top-area share       share of all completed activities that came from the person's
                       single most common area (lower = more balanced across areas)
  mood, last 2 weeks   average mood in the final 14 days

Because every person lived the same days under every policy, we also report
the average of the per-person differences (one policy minus the other) with a
95% interval. This is a fairer comparison than looking at whether the two
policies' intervals overlap.

Finally, we run everything again with no social avoidance, to see whether the
"Rules only vs Random" result depends on that one assumption.

Usage:  python experiments/simulation_study.py
Writes: results/simulation_results.csv, results/simulation_no_social_avoidance.csv
        and docs/figures/simulation.png
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from bass import simulation  # noqa: E402

MEASURES = {
    "completion_rate": "Completion rate",
    "top_area_share": "Top-area share (lower = more balanced)",
    "mood_last_two_weeks": "Mood, last 2 weeks",
}
N_PEOPLE = 150


def mean_and_interval(values):
    values = np.asarray(values, dtype=float)
    mean = values.mean()
    half_width = 1.96 * values.std(ddof=1) / np.sqrt(len(values))
    return mean, mean - half_width, mean + half_width


def summary_table(results):
    rows = []
    for policy, people in results.items():
        for key, label in MEASURES.items():
            mean, low, high = mean_and_interval([p[key] for p in people])
            rows.append({"policy": policy, "measure": label, "mean": mean, "low_95": low, "high_95": high})
    return pd.DataFrame(rows)


def head_to_head(results, first, second, key):
    """Per-person difference (first minus second): average, 95% interval, and number of people
    for whom `first` was higher."""
    diff = [a[key] - b[key] for a, b in zip(results[first], results[second])]
    mean, low, high = mean_and_interval(diff)
    return (f"  {first} minus {second}: {mean:+.3f} (95% interval {low:+.3f} to {high:+.3f}), "
            f"higher for {sum(d > 0 for d in diff)} of {len(diff)} people")


def main():
    print(f"Simulating {N_PEOPLE} people for {simulation.DAYS} days under each policy...")
    results = simulation.run(N_PEOPLE)
    table = summary_table(results)

    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    table.to_csv(out / "simulation_results.csv", index=False)

    wide = table.pivot(index="policy", columns="measure", values="mean").loc[list(results), list(MEASURES.values())]
    print("\nAverage per person:")
    print(wide.round(3).to_string())

    print("\nHead-to-head, completion rate (same people, same days):")
    for first, second in [("Rules only", "Random"), ("BASS", "Rules only"),
                          ("BASS + model", "BASS"), ("BASS + model", "Random")]:
        print(head_to_head(results, first, second, "completion_rate"))
    print("\nHead-to-head, mood in the last 2 weeks:")
    for first, second in [("BASS + model", "Random"), ("BASS + model", "BASS")]:
        print(head_to_head(results, first, second, "mood_last_two_weeks"))

    draw_figure(table, list(results), ROOT / "docs" / "figures" / "simulation.png")

    print("\nSame study with no social avoidance (everyone finds social tasks as easy as others):")
    no_avoidance = simulation.run(N_PEOPLE, social_avoidance=False)
    summary_table(no_avoidance).to_csv(out / "simulation_no_social_avoidance.csv", index=False)
    for policy, people in no_avoidance.items():
        print(f"  {policy:<14} completion rate {np.mean([p['completion_rate'] for p in people]):.3f}")
    print(head_to_head(no_avoidance, "Rules only", "Random", "completion_rate"))

    print(f"\nSaved results in {out} and docs/figures/simulation.png")


def draw_figure(table, policies, path):
    """Dot-and-interval chart for completion rate and balance."""
    blue, grey, ink = "#257de0", "#666666", "#191919"
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.2), sharey=True)
    y = np.arange(len(policies))[::-1]
    for ax, label in zip(axes, list(MEASURES.values())[:2]):
        part = table[table["measure"] == label].set_index("policy").loc[policies]
        for yi, (policy, row) in zip(y, part.iterrows()):
            color = blue if policy.startswith("BASS") else grey
            ax.plot([row["low_95"], row["high_95"]], [yi, yi], color=color, lw=2)
            ax.plot(row["mean"], yi, "o", color=color, ms=8, mec="white", mew=1.5)
            ax.annotate(f"{row['mean']:.2f}", (row["high_95"], yi), xytext=(6, 0),
                        textcoords="offset points", va="center", fontsize=9, color=ink)
        ax.set_title(label, loc="left", fontsize=11, fontweight="bold", color=ink)
        ax.grid(axis="x", color="#e6e6e6")
        ax.spines[["top", "right"]].set_visible(False)
        low, high = part["low_95"].min(), part["high_95"].max()
        ax.set_xlim(low - 0.03, high + 0.05)
    axes[0].set_yticks(y, policies)
    fig.text(0, -0.05, f"Average over {N_PEOPLE} simulated people with 95% interval. "
             "Each person lived the same 60 days under every policy.", fontsize=8.5, color=grey)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    main()
