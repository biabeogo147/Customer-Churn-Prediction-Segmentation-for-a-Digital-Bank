"""Reproduce descriptive EDA on the original one-row-per-customer Kaggle data."""

import argparse
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter


ROOT = Path(__file__).resolve().parents[1]
PROFILE_LABELS = {
    "credit_score": "Credit score", "age": "Age", "tenure": "Tenure", "balance": "Balance",
    "products_number": "Products", "active_member": "Active", "estimated_salary": "Salary", "churn": "Churn",
}
AGE_BINS = [18, 30, 40, 50, 60, np.inf]
AGE_LABELS = ["18–29", "30–39", "40–49", "50–59", "60+"]


def group_churn(churn, dimension, groups):
    table = churn.groupby(groups.rename("group"), observed=True).agg(customers="size", churn_cases="sum").reset_index()
    return table.assign(dimension=dimension, churn_rate=table.churn_cases / table.customers)


def analyze(customers, output):
    age = customers.age
    balance = customers.balance
    positive = balance[balance.gt(0)]
    if (customers.empty or customers.customer_id.isna().any() or customers.customer_id.duplicated().any()
            or not customers.churn.isin([0, 1]).all() or not np.isfinite(customers[list(PROFILE_LABELS)]).all().all()
            or not age.ge(18).all() or not age.mod(1).eq(0).all() or not balance.ge(0).all()
            or not customers.products_number.ge(1).all() or not customers.products_number.mod(1).eq(0).all()
            or not customers.active_member.isin([0, 1]).all()):
        raise ValueError("Expected unique customer profiles with complete numeric fields and a binary churn label.")

    age_groups = pd.cut(age, AGE_BINS, labels=AGE_LABELS, right=False)
    product_groups = customers.products_number
    cuts = positive.quantile([.25, .50, .75]).dropna().unique().tolist()
    edges = [0, *cuts, np.inf]
    balance_groups = pd.cut(balance, edges, right=True,
                            labels=[f"Positive {index}" for index in range(1, len(edges))])
    balance_groups = balance_groups.cat.add_categories(["Zero balance"]).fillna("Zero balance")
    balance_groups = balance_groups.cat.reorder_categories(["Zero balance", *balance_groups.cat.categories[:-1]])
    groups = pd.concat([
        group_churn(customers.churn, "age", age_groups),
        group_churn(customers.churn, "products", product_groups),
        group_churn(customers.churn, "balance", balance_groups),
    ], ignore_index=True)[["dimension", "group", "customers", "churn_cases", "churn_rate"]]
    bounds = pd.DataFrame({"group": ["Zero balance", *balance_groups.cat.categories[1:]],
                           "lower_eur": [0, *edges[:-1]], "upper_eur": [0, *edges[1:]]})
    groups = groups.merge(bounds.assign(dimension="balance"), on=["dimension", "group"], how="left")
    groups["upper_eur"] = groups.upper_eur.replace(np.inf, np.nan)
    product_activity = (customers.groupby(["products_number", "active_member"]).churn
                        .agg(customers="size", churn_cases="sum").reset_index())
    product_activity["churn_rate"] = product_activity.churn_cases / product_activity.customers

    data = {"age": age, "positive_balance": positive}
    summary = pd.DataFrame({name: values.describe() for name, values in data.items()}).T
    for name, values in data.items():
        q1, q3 = summary.loc[name, ["25%", "75%"]]
        lower, upper = q1 - 1.5 * (q3 - q1), q3 + 1.5 * (q3 - q1)
        summary.loc[name, ["lower_fence", "upper_fence", "outside_fences"]] = (
            lower, upper, int((values.lt(lower) | values.gt(upper)).sum()),
        )
    correlations = customers[list(PROFILE_LABELS)].corr(method="spearman")

    output.mkdir(parents=True, exist_ok=True)
    groups.to_csv(output / "churn_by_group.csv", index=False)
    product_activity.to_csv(output / "churn_by_products_and_activity.csv", index=False)
    summary.to_csv(output / "profile_summary.csv", index_label="variable")
    correlations.to_csv(output / "profile_correlations.csv", index_label="variable")
    plot_profiles(age, positive, balance.eq(0).sum(), correlations, output)

    rows = ["| Dimension | Group | Customers | Churn cases | Churn rate |", "|---|---|---:|---:|---:|"]
    for row in groups.itertuples(index=False):
        label = row.group
        if row.dimension == "balance" and label != "Zero balance":
            upper = "∞)" if pd.isna(row.upper_eur) else f"{row.upper_eur:,.4f}]"
            label = f"{label} ({row.lower_eur:,.4f}, {upper} EUR"
        rows.append(f"| {row.dimension} | {label} | {row.customers:,} | {row.churn_cases:,} | {row.churn_rate:.2%} |")
    most_related = correlations.churn.drop("churn").abs().dropna().sort_values(ascending=False).index[:2]
    coefficients = ", ".join(f"{PROFILE_LABELS[name]} ({correlations.loc[name, 'churn']:+.3f})" for name in most_related)
    counts = "\n".join(f"- {PROFILE_LABELS.get(name, 'Positive balance')}: {int(row.outside_fences)} outside the 1.5 IQR fences."
                       for name, row in summary.iterrows())
    (output / "EDA_KAGGLE.md").write_text(
        f"# Original Kaggle customer profiles\n\n{len(customers):,} customer records and "
        f"{customers.churn.sum():,} positive, undated churn labels ({customers.churn.mean():.2%}).\n\n"
        "![Age and positive balance distributions](profile_distributions.png)\n\n"
        f"{balance.eq(0).sum():,} legitimate zero balances. Positive balance bins use distinct empirical quartile "
        "cuts, with equal-to-cut amounts in the lower group. Valid tail values are retained.\n\n"
        f"{counts}\n\n" + "\n".join(rows) + "\n\n"
        "![Spearman rank correlations](profile_correlations.png)\n\n"
        f"Largest absolute rank correlations with churn among these fields: {coefficients}. "
        "These are descriptive associations for this sample. "
        "The product-by-activity table supports comparison with the activity mix and shows small groups.\n",
        encoding="utf-8",
    )


def plot_profiles(age, positive, zero_balances, correlations, output):
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.3), layout="constrained")
    for ax, values, title, unit in zip(axes, [age, positive], ["Age", "Positive balance"], ["Years", "EUR"]):
        if len(values):
            ax.hist(values, bins=18, weights=np.full(len(values), 1 / len(values)),
                    color="#437393", edgecolor="white")
            ax.axvline(values.median(), color="#ba6e23", linestyle="--", label="Median")
            ax.legend(frameon=False)
        ax.set(title=f"{title} (n={len(values):,})", xlabel=unit, ylabel="Share of panel sample")
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(axis="y", alpha=.2)
    axes[1].text(.02, .92, f"{zero_balances:,} zero balances shown separately", transform=axes[1].transAxes, fontsize=8)
    fig.savefig(output / "profile_distributions.png", dpi=170)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.2, 5), layout="constrained")
    labels = [PROFILE_LABELS[name] for name in correlations]
    image = ax.imshow(correlations, vmin=-1, vmax=1, cmap="RdBu_r")
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    ax.set_yticks(range(len(labels)), labels)
    for row, values in enumerate(correlations.to_numpy()):
        for col, value in enumerate(values):
            ax.text(col, row, f"{value:.2f}" if np.isfinite(value) else "–", ha="center", va="center",
                    fontsize=8, color="white" if abs(value) > .62 else "#212a3a")
    fig.colorbar(image, ax=ax, label="Spearman rank coefficient", shrink=.82)
    fig.savefig(output / "profile_correlations.png", dpi=170)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers", type=Path, default=ROOT / "data" / "Bank Customer Churn Prediction.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "01_eda/kaggle")
    args = parser.parse_args()
    customers = pd.read_csv(args.customers, usecols=["customer_id", *PROFILE_LABELS])
    analyze(customers, args.output_dir)
    print(f"Kaggle profile EDA: {len(customers):,} customers, {customers.churn.sum():,} churn cases.")


if __name__ == "__main__":
    main()
