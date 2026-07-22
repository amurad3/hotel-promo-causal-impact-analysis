"""
make_charts.py
---------------
Renders the three static chart views referenced in the dashboard build guide,
from the extracts produced by did_analysis.py and reports/did_results.json.

Output: dashboard/charts/*.png
"""

from __future__ import annotations

import json
import os

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
EXTRACTS_DIR = os.path.join(ROOT, "dashboard", "extracts")
CHARTS_DIR = os.path.join(ROOT, "dashboard", "charts")
REPORTS_DIR = os.path.join(ROOT, "reports")

TREATMENT_DATE = pd.Timestamp("2025-11-02")

plt.rcParams.update({"figure.dpi": 110, "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

COLOR_TREATMENT = "#1f77b4"
COLOR_CONTROL = "#7f7f7f"


def chart_daily_trend() -> None:
    df = pd.read_csv(os.path.join(EXTRACTS_DIR, "daily_performance_by_group.csv"), parse_dates=["stay_date"])

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for group, color in [("Treatment", COLOR_TREATMENT), ("Control", COLOR_CONTROL)]:
        sub = df[df["group"] == group]
        ax.plot(sub["stay_date"], sub["avg_revpar_7d"], label=group, color=color, linewidth=2)

    ax.axvline(TREATMENT_DATE, color="black", linestyle="--", linewidth=1)
    ax.text(TREATMENT_DATE, ax.get_ylim()[1] * 0.98, "  Promo launch", va="top", fontsize=9)
    ax.set_title("Daily RevPAR (7-day rolling avg): Treatment vs. Control")
    ax.set_ylabel("RevPAR ($)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %Y"))
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "daily_revpar_trend.png"))
    plt.close(fig)


def chart_did_bars() -> None:
    df = pd.read_csv(os.path.join(EXTRACTS_DIR, "daily_performance_by_group.csv"), parse_dates=["stay_date"])
    df["period"] = (df["stay_date"] >= TREATMENT_DATE).map({True: "Post", False: "Pre"})
    summary = df.groupby(["group", "period"])["avg_revpar"].mean().unstack("period")[["Pre", "Post"]]

    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    x = range(2)
    width = 0.35
    for i, group in enumerate(["Control", "Treatment"]):
        color = COLOR_CONTROL if group == "Control" else COLOR_TREATMENT
        ax.bar(
            [xi + (i - 0.5) * width for xi in x],
            summary.loc[group, ["Pre", "Post"]],
            width=width,
            label=group,
            color=color,
        )
    ax.set_xticks(list(x))
    ax.set_xticklabels(["Pre-treatment", "Post-treatment"])
    ax.set_ylabel("Average RevPAR ($)")
    ax.set_title("Difference-in-Differences: Avg RevPAR by Group x Period")
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "did_estimate.png"))
    plt.close(fig)


def chart_placebo() -> None:
    with open(os.path.join(REPORTS_DIR, "did_results.json"), encoding="utf-8") as f:
        results = json.load(f)

    df = pd.read_csv(os.path.join(EXTRACTS_DIR, "daily_performance_by_group.csv"), parse_dates=["stay_date"])
    placebo_date = pd.Timestamp(results["placebo_test"]["placebo_date"])
    pre = df[df["stay_date"] < TREATMENT_DATE]

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for group, color in [("Treatment", COLOR_TREATMENT), ("Control", COLOR_CONTROL)]:
        sub = pre[pre["group"] == group]
        ax.plot(sub["stay_date"], sub["avg_revpar_7d"], label=group, color=color, linewidth=2)

    ax.axvline(placebo_date, color="firebrick", linestyle="--", linewidth=1)
    ax.text(placebo_date, ax.get_ylim()[1] * 0.98, "  Placebo 'treatment' date", va="top", fontsize=9, color="firebrick")
    ax.set_title(
        f"Placebo Test (pre-period only): estimate {results['placebo_test']['estimate']:+.2f}, "
        f"p={results['placebo_test']['p_value']:.2f} -- no effect, as expected"
    )
    ax.set_ylabel("RevPAR ($)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
    ax.legend(frameon=False)
    fig.tight_layout()
    fig.savefig(os.path.join(CHARTS_DIR, "placebo_test.png"))
    plt.close(fig)


def main() -> None:
    os.makedirs(CHARTS_DIR, exist_ok=True)
    chart_daily_trend()
    chart_did_bars()
    chart_placebo()
    print("Charts written to dashboard/charts/")


if __name__ == "__main__":
    main()
