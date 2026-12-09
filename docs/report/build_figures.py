"""Build report figures and monitoring tables from the reference analyses."""

from calendar import month_abbr
from pathlib import Path
from runpy import run_path
from shutil import copyfile

import matplotlib
import pandas as pd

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


def write_latex_table(name, alignment, headings, rows):
    row_end = r" \\" + "\n"
    body = row_end.join(" & ".join(row) for row in rows) + row_end
    (ASSETS / name).write_text(
        f"\\begin{{tabular}}{{{alignment}}}\n\\toprule\n" + " & ".join(headings) + row_end
        + "\\midrule\n" + body + "\\bottomrule\n\\end{tabular}\n",
        encoding="utf-8",
    )


def save_monitoring_evidence():
    module = PROJECT_DIR / "06_model_monitoring"
    output = module / "output"
    distributions = pd.read_csv(output / "feature_distributions.csv")
    plot = run_path(str(module / "distribution_plot.py"))["plot_distributions"]
    figure = plot(distributions)
    figure.savefig(ASSETS / "monitoring_distributions.pdf", metadata=PDF_METADATA)
    plt.close(figure)

    features = ["login_change", "transaction_change", "inflow_change"]
    bounds = distributions.loc[distributions.cohort.eq("train")].pivot(index="bin", columns="feature", values="upper")
    write_latex_table("monitoring_bins.tex", "@{}rrrr@{}", ["Interval", "App logins", "Transactions", "Inflow"], (
        [str(index), *(r"$+\infty$" if value == float("inf") else f"{100 * value:.3f}" for value in values)]
        for index, *values in bounds[features].itertuples(name=None)
    ))

    measures = {
        "login_missing_rate": "Missing login records", "salary_loss_rate": "Payroll interruption",
        "inflow_change": "Median inflow change", "transaction_change": "Median transaction change",
        "transaction_trend": "Median transaction trend", "app_failure_rate": "App attempt failures",
        "open_ticket_rate": "Open support backlog",
    }
    drift = pd.read_csv(output / "drift.csv").set_index(["metric", "scenario"])
    rows = []
    for measure, label in measures.items():
        block = drift.loc[measure].loc[["normal", "telemetry", "financial"]]
        normal = block.loc["normal"]
        multiplier = 1 if normal.unit == "txn_per_month" else 100
        numeric = [normal.reference, normal.normal_expected, normal.warning_threshold, *block.current]
        values = [f"{multiplier * value:.3f}" if pd.notna(value) else "---" for value in numeric]
        for index, status in enumerate(block.status, 3):
            if status == "warning":
                values[index] += r"\textsuperscript{*}"
        rows.append([label, *values])
    write_latex_table("monitoring_thresholds.tex", "@{}lrrrrrr@{}",
                      ["Measure", "Dec. train", "Q2 center", "Threshold", "Normal", "Telemetry", "Financial"], rows)

    profiles = pd.read_csv(PROJECT_DIR / "data" / "Bank Customer Churn Prediction.csv",
                           usecols=["customer_id", "age", "gender", "country"]).set_index("customer_id", verify_integrity=True)
    splits = pd.read_csv(PROJECT_DIR / "04_model_development" / "output" / "splits.csv")
    snapshots = pd.read_csv(output / "snapshot_scores.csv")
    cohorts = {"December train": splits.loc[splits.split.eq("train"), "customer_id"],
               "March scoring": snapshots.query("as_of_date == '2025-03-31' and scenario == 'normal'").customer_id}
    for scenario in ("normal", "telemetry", "financial"):
        cohorts[f"June {scenario}"] = snapshots.query("as_of_date == '2025-06-30' and scenario == @scenario").customer_id
    rows = []
    for name, ids in cohorts.items():
        members = profiles.loc[ids]
        shares = [members.gender.eq("Female").mean(),
                  *(members.country.eq(country).mean() for country in ("France", "Germany", "Spain"))]
        rows.append([name, f"{len(members):,}", f"{members.age.median():g}", *(f"{100 * share:.1f}" for share in shares)])
    write_latex_table("monitoring_cohorts.tex", "@{}lrrrrrr@{}",
                      ["Cohort", "Customers", "Median age", "Female", "France", "Germany", "Spain"], rows)

    transitions = pd.read_csv(output / "transitions.csv")
    cluster_order = ["P", "E", "R", "L", "S"]
    for scenario in ("normal", "financial"):
        rows = []
        for starting, group in transitions.loc[transitions.scenario.eq(scenario)].groupby("from_cluster"):
            cells = [f"{row.customers:,} ({100 * row.row_share:.1f}\\%)" if pd.notna(row.row_share) else "---"
                     for row in group.sort_values("to_cluster").itertuples(index=False)]
            rows.append([cluster_order[starting], *cells, f"{group.customers.sum():,}"])
        write_latex_table(f"monitoring_transitions_{scenario}.tex", "@{}lrrrrrr@{}",
                          ["March", *cluster_order, "Total"], rows)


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
    profile_eda = PROJECT_DIR / "01_eda" / "kaggle"
    for name in ("profile_distributions.png", "profile_correlations.png"):
        copyfile(profile_eda / name, ASSETS / name)
    save_monitoring_evidence()


if __name__ == "__main__":
    main()
