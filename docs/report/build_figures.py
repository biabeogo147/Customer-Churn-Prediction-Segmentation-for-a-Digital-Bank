"""Build the report's English figures from the existing seed 42 EDA summaries."""

from calendar import month_abbr
from pathlib import Path
from runpy import run_path

import matplotlib

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter


REPORT_DIR = Path(__file__).resolve().parent
PROJECT_DIR = REPORT_DIR.parents[1]
ASSETS = REPORT_DIR / "assets"
TEAL = "#12646b"
RUST = "#9b4e2f"
REFERENCE = "#697680"
MONTH_TICKS = (1, 4, 7, 9, 12)
PDF_METADATA = {"CreationDate": None, "ModDate": None}


def set_month_axis(ax):
    ax.axhline(1, color=REFERENCE, linewidth=0.8, alpha=0.55)
    ax.axvline(9, color=REFERENCE, linestyle=":", linewidth=1)
    ax.set_xticks(MONTH_TICKS, [month_abbr[month] for month in MONTH_TICKS])
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", color="#dae2e6", linewidth=0.6)
    ax.set_axisbelow(True)
    ax.spines[["top", "right"]].set_visible(False)


def save_channel_figure(monthly, baseline):
    fig, axes = plt.subplots(1, 3, figsize=(9.4, 3.45), sharey=True, layout="constrained")
    panels = (
        ("app_txn", "App"),
        ("other_txn", "ATM and branch"),
        ("txn_count", "All channels"),
    )
    cohorts = (
        (True, "Affected", TEAL, "-", "o"),
        (False, "Comparison", RUST, "--", "s"),
    )
    for ax, (metric, title) in zip(axes, panels):
        for exposed, label, color, style, marker in cohorts:
            values = monthly.xs(exposed, level="app_incident_exposed")[metric]
            normalized = values / values.reindex(baseline).mean()
            ax.plot(normalized.index.str[-2:].astype(int), normalized, label=label, color=color,
                    linestyle=style, linewidth=2.2, marker=marker, markersize=4)
        set_month_axis(ax)
        ax.set_title(title, loc="left", fontweight="semibold")
    axes[0].set_ylabel("Relative to cohort baseline")
    fig.supxlabel("Month in 2024")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside upper center", ncols=2, frameon=False)
    fig.savefig(ASSETS / "channel_switching.pdf", metadata=PDF_METADATA)
    plt.close(fig)


def save_silent_churn_figure(trend):
    fig, ax = plt.subplots(figsize=(8.4, 3.55), layout="constrained")
    months = trend.index.str[-2:].astype(int)
    ax.plot(months, trend.login_ratio, label="App logins", color=TEAL, linewidth=2.4, marker="o", markersize=5)
    ax.plot(months, trend.inflow_ratio, label="Cash inflow", color=RUST, linewidth=2.4,
            linestyle="--", marker="s", markersize=5)
    set_month_axis(ax)
    ax.set(xlabel="Month in 2024", ylabel="Mean relative to customer baseline", ylim=(0, None))
    fig.legend(*ax.get_legend_handles_labels(), loc="outside upper center", ncols=2, frameon=False)
    fig.savefig(ASSETS / "silent_churn.pdf", metadata=PDF_METADATA)
    plt.close(fig)


def main():
    eda = run_path(str(PROJECT_DIR / "01_eda" / "analyze_raw_pilot.py"))
    data, _ = eda["load_monthly_data"](
        PROJECT_DIR / "data" / "clean",
        PROJECT_DIR / "data" / "Bank Customer Churn Prediction.csv",
        allow_replay=False,
    )
    _, _, monthly = eda["summarize_behavior"](data)
    _, trend = eda["summarize_silent_churn"](data)
    if trend.empty:
        raise ValueError("The report figures require a non-empty Silent Churn group.")
    plt.rcParams.update({"font.size": 12, "pdf.fonttype": 42})
    save_channel_figure(monthly, eda["BASELINE"])
    save_silent_churn_figure(trend)


if __name__ == "__main__":
    main()
