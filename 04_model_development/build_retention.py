"""Combine held-out churn scores with label-free segments for both experiments."""

import argparse
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter


HERE = Path(__file__).resolve().parent


def combine(scores, assignments, profiles, splits):
    if scores.empty or scores.duplicated(["experiment", "customer_id"]).any():
        raise ValueError("Scores must contain one record for each experiment and test customer.")
    if set(scores.experiment) != {"A", "B"}:
        raise ValueError("Both experiments must supply test scores.")
    test_ids = set(splits.loc[splits.split.eq("test"), "customer_id"])
    if splits.customer_id.duplicated().any() or any(set(group.customer_id) != test_ids for _, group in scores.groupby("experiment")):
        raise ValueError("Both experiments must use the complete test partition from splits.csv.")

    customers = (
        scores.merge(assignments[["customer_id", "cluster_id"]], how="left", on="customer_id", validate="many_to_one")
        .merge(profiles[["cluster_id", "persona", "action"]], how="left", on="cluster_id", validate="many_to_one")
    )
    if customers[["cluster_id", "persona", "action"]].isna().any().any():
        raise ValueError("Each scored customer must match a segment with a defined action.")
    customers["recommended_action"] = customers.action.where(customers.top_10.astype(bool), "Theo dõi định kỳ")
    summary = customers.groupby(["experiment", "cluster_id", "persona", "action"], as_index=False).agg(
        test_customers=("customer_id", "size"), observed_churn_rate=("actual_churn", "mean"),
        mean_probability=("probability", "mean"), priority_contacts=("top_10", "sum"),
    )
    return customers.sort_values(["experiment", "probability", "customer_id"], ascending=[True, False, True]), summary


def save_report(summary, destination):
    lines = [
        "# Rủi ro churn theo phân khúc", "",
        "Hai bảng dưới đây dùng cùng khách test. A dùng nhãn Kaggle và B dùng nhãn mô phỏng quý I/2025.",
        "Cột ưu tiên đếm số khách nằm trong 10% có điểm cao nhất của từng thí nghiệm. Hành động là gợi ý từ hồ sơ cụm.", "",
        "| Thí nghiệm | Cụm | Phân khúc | Khách test | Tỷ lệ churn | Điểm trung bình | Ưu tiên | Hành động khi ưu tiên |",
        "|---|---:|---|---:|---:|---:|---:|---|",
    ]
    for row in summary.itertuples(index=False):
        lines.append(f"| {row.experiment} | {row.cluster_id} | {row.persona} | {row.test_customers} | "
                     f"{row.observed_churn_rate:.1%} | {row.mean_probability:.1%} | {row.priority_contacts} | {row.action} |")
    lines.extend(["", "[Tổng hợp theo cụm](segment_risk.csv) · [Hành động theo khách](customer_actions.csv)", "",
                  "![Điểm churn theo cụm](segment_risk.png)", ""])
    (destination / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")

    scores = summary.pivot(index="cluster_id", columns="experiment", values="mean_probability")
    fig, ax = plt.subplots(figsize=(8, 4.5), layout="constrained")
    scores.plot.bar(ax=ax, rot=0, color=["#136768", "#a16432"])
    ax.set(xlabel="Cluster ID", ylabel="Mean churn score on test customers")
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.legend(title="Experiment", frameon=False)
    ax.grid(axis="y", alpha=.2)
    fig.savefig(destination / "segment_risk.png", dpi=150)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=HERE / "output")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    scores = pd.read_csv(args.input_dir / "classification/test_scores.csv")
    assignments = pd.read_csv(args.input_dir / "segmentation/assignments.csv")
    profiles = pd.read_csv(args.input_dir / "segmentation/profiles.csv")
    splits = pd.read_csv(args.input_dir / "splits.csv")
    combined, summary = combine(scores, assignments, profiles, splits)
    destination = args.output_dir or args.input_dir / "retention"
    destination.mkdir(parents=True, exist_ok=True)
    combined.to_csv(destination / "customer_actions.csv", index=False)
    summary.to_csv(destination / "segment_risk.csv", index=False)
    save_report(summary, destination)
    print(f"Retention matrix: {len(combined):,} scenario-customer scores across {len(summary)} scenario-cluster groups.")


if __name__ == "__main__":
    main()
