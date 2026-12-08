"""Build month-end customer snapshots from the cleaned monthly tables."""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
KEY = ["customer_id", "month"]
MONTHS = [f"2024-{month:02}" for month in range(1, 13)]
BASELINE = MONTHS[5:8]
SEPTEMBER = MONTHS[8]
FOLLOWUP = MONTHS[9:]
CUTOFF = "2024-12-31"
PROFILE_FIELDS = [
    "customer_id", "country", "gender", "age", "tenure", "credit_score",
    "products_number", "credit_card", "active_member", "balance", "estimated_salary",
]
TRANSACTION_NUMBERS = ["txn_count", "txn_amount", "app_txn", "monthly_inflow", "ending_balance"]
BEHAVIOR_NUMBERS = ["app_attempts", "app_failures", "app_logins", "tickets_opened", "tickets_open_eom"]
TRANSACTION_FIELDS = [*KEY, *TRANSACTION_NUMBERS, "last_txn_date", "salary_received"]
BEHAVIOR_FIELDS = [*KEY, *BEHAVIOR_NUMBERS, "app_incident_exposed"]
DEFINITIONS = {
    "customer_id": "Metadata. The unique Kaggle customer key.",
    "as_of_date": "Metadata. Snapshot date, 2024-12-31.",
    "country": "Audit metadata. Country in the Kaggle profile.",
    "gender": "Audit metadata. Gender in the Kaggle profile.",
    "login_months_baseline": "Coverage metadata. Number of observed app login counts in June–August, including zeros.",
    "login_months_3m": "Coverage metadata. Number of observed app login counts in October–December, including zeros.",
    "age": "Kaggle profile. Age in years.",
    "tenure": "Kaggle profile. Tenure as recorded in Kaggle.",
    "credit_score": "Kaggle profile. Credit score.",
    "products_number": "Kaggle profile. Number of products.",
    "credit_card": "Kaggle profile. Card ownership flag.",
    "active_member": "Kaggle profile. Active membership flag.",
    "balance": "Kaggle profile. EUR balance used to initialize the simulation in January.",
    "estimated_salary": "Kaggle profile. Estimated salary in EUR.",
    "recency_days": "RFM. Days between the latest observed transaction in January–December and 31 December. Blank if no transaction was observed.",
    "transaction_count_3m": "RFM. Total successful transactions in October–December.",
    "transaction_amount_3m": "RFM. Total successful transaction amount in October–December, in EUR.",
    "avg_transaction_value_3m": "RFM. October–December transaction amount divided by the total transaction count, in EUR per transaction.",
    "transaction_count_1m": "Behavior. Successful transactions in December.",
    "transaction_trend_6m": "Behavior. Ordinary least-squares slope of monthly transaction counts from July through December, in transactions per month.",
    "inactive_months_3m": "Behavior. Number of months with zero successful transactions in October–December.",
    "transaction_change": "Behavior. October–December mean monthly transaction count divided by June–August mean, minus one.",
    "login_change": "Behavior. October–December mean observed logins divided by June–August mean, minus one. Requires at least two observed monthly counts in each window.",
    "app_share_3m": "Behavior. Successful app transactions divided by total successful transactions in October–December.",
    "app_share_change": "Behavior. October–December app share minus June–August app share, using window sums. A difference of 0.10 represents 10 percentage points.",
    "incident_failure_rate": "Service. September failed app attempts divided by all September app attempts.",
    "app_failure_rate_3m": "Service. Failed app attempts divided by all app attempts in October–December.",
    "tickets_opened_3m": "Service. Sum of tickets opened from October through December.",
    "unresolved_issues": "Service. Number of open tickets at the end of December.",
    "recovery_status": "Service. Eligibility requires September exposure and a count at most 80% of baseline, with June–August mean count at least five and app share at least 0.50. `recovered` means the first October–December month reaching at least 90% of the baseline mean was observed. Other values are `not_recovered` and `not_eligible`.",
    "monthly_inflow_sum_3m": "Finance. Sum of monthly inflows from October through December, in EUR.",
    "inflow_change": "Finance. October–December inflow divided by June–August inflow, minus one.",
    "avg_ending_balance_3m": "Finance. Mean month-end balance from October through December, in EUR.",
    "ending_balance_delta": "Finance. December minus August month-end balance, in EUR.",
    "salary_loss_flag": "Finance. One if October–November or November–December both show no salary received, zero otherwise. Blank when fewer than two June–August months show salary received.",
}


def require_unique_keys(frame, keys, source):
    if frame[keys].isna().any().any() or frame.duplicated(keys).any():
        raise ValueError(f"{source} requires nonmissing, unique {' and '.join(keys)} keys.")


def prepare_monthly(transactions, behavior, customers, cutoff_month=MONTHS[-1]):
    transactions = transactions.loc[transactions.month.isna() | transactions.month.le(cutoff_month), TRANSACTION_FIELDS].copy()
    behavior = behavior.loc[behavior.month.isna() | behavior.month.le(cutoff_month), BEHAVIOR_FIELDS].copy()
    require_unique_keys(transactions, KEY, "Transactions")
    require_unique_keys(behavior, KEY, "Behavior")
    require_unique_keys(customers, ["customer_id"], "Kaggle profiles")
    txn_keys = pd.MultiIndex.from_frame(transactions[KEY])
    behavior_keys = pd.MultiIndex.from_frame(behavior[KEY])
    if len(txn_keys) != len(behavior_keys) or not txn_keys.isin(behavior_keys).all():
        raise ValueError("Transactions and behavior must have identical customer-month keys.")
    expected = pd.MultiIndex.from_product([customers.customer_id, MONTHS], names=KEY)
    historical_keys = txn_keys[txn_keys.get_level_values("month") <= MONTHS[-1]]
    if customers.empty or len(historical_keys) != len(expected) or not historical_keys.isin(expected).all():
        raise ValueError("Every Kaggle customer must have a complete January–December 2024 grid.")
    continuation = transactions.loc[transactions.month.gt(MONTHS[-1]), KEY]
    if cutoff_month != MONTHS[-1]:
        months = pd.period_range("2025-01", cutoff_month, freq="M").astype(str)
        if not continuation.customer_id.isin(customers.customer_id).all() or not continuation.month.isin(months).all():
            raise ValueError("Extended history requires known customers and valid months.")
        by_customer = continuation.groupby("customer_id").month.agg(["size", "max"])
        expected_months = by_customer["max"].map(dict(zip(months, range(1, len(months) + 1))))
        if not by_customer["size"].eq(expected_months).all() or cutoff_month not in continuation.month.values:
            raise ValueError("Extended history must be contiguous and include the requested snapshot month.")

    for frame, columns in ((transactions, TRANSACTION_NUMBERS), (behavior, BEHAVIOR_NUMBERS)):
        for col in columns:
            values = pd.to_numeric(frame[col], errors="raise")
            observed = values.dropna()
            if not np.isfinite(observed).all() or observed.lt(0).any() or (col != "app_logins" and values.isna().any()):
                raise ValueError(f"{col} must contain finite nonnegative values, with blanks allowed for app_logins.")
            frame[col] = values.astype(float)

    for frame, col in ((transactions, "salary_received"), (behavior, "app_incident_exposed")):
        flags = frame[col].astype("string").str.lower().map({"true": True, "false": False, "1": True, "0": False})
        if flags.isna().any():
            raise ValueError(f"{col} must contain observed boolean values.")
        frame[col] = flags.astype(bool)

    dates = pd.to_datetime(transactions.last_txn_date, format="%Y-%m-%d", errors="raise")
    observed_date = dates.notna()
    matching_month = dates[observed_date].dt.strftime("%Y-%m").eq(transactions.loc[observed_date, "month"])
    if not matching_month.all() or not observed_date.eq(transactions.txn_count.gt(0)).all():
        raise ValueError("Each transaction date must match its observation month and be present for positive counts only.")
    transactions["last_txn_date"] = dates
    return transactions.merge(behavior, on=KEY, validate="one_to_one")


def ratio(numerator, denominator):
    return numerator.div(denominator.where(denominator.gt(0)))


def build_features(transactions, behavior, profiles, as_of=CUTOFF):
    """Return one row per customer observed at the specified month end."""
    cutoff = pd.Timestamp(as_of)
    if pd.isna(cutoff) or cutoff < pd.Timestamp(CUTOFF) or not cutoff.is_month_end or cutoff != cutoff.normalize():
        raise ValueError("The snapshot date must be a month end on or after 2024-12-31.")
    cutoff_month = cutoff.strftime("%Y-%m")
    window = pd.period_range(end=cutoff_month, periods=12, freq="M").astype(str).tolist()
    recent = window[-3:]
    baseline = BASELINE if cutoff_month == MONTHS[-1] else window[-6:-3]
    profiles = profiles[PROFILE_FIELDS]
    monthly = prepare_monthly(transactions, behavior, profiles, cutoff_month)
    history = monthly.pivot(index="customer_id", columns="month")
    observed = monthly.loc[monthly.month.eq(cutoff_month), "customer_id"]
    history = history.loc[history.index.isin(observed)]
    counts = history["txn_count"]
    base_counts = counts[baseline].sum(axis=1)
    recent_counts = counts[recent].sum(axis=1)
    amounts = history["txn_amount"][recent].sum(axis=1)
    app_share = ratio(history["app_txn"][recent].sum(axis=1), recent_counts)
    base_app_share = ratio(history["app_txn"][baseline].sum(axis=1), base_counts)
    logins = history["app_logins"]
    baseline_login_months = logins[baseline].count(axis=1)
    recent_login_months = logins[recent].count(axis=1)
    login_change = ratio(logins[recent].mean(axis=1), logins[baseline].mean(axis=1)) - 1
    incident_base_counts = counts[BASELINE].sum(axis=1)
    incident_base_mean = incident_base_counts / len(BASELINE)
    incident_base_app_share = ratio(history["app_txn"][BASELINE].sum(axis=1), incident_base_counts)
    eligible = (
        incident_base_mean.ge(5) & incident_base_app_share.ge(0.50)
        & history["app_incident_exposed"][SEPTEMBER].astype(bool)
        & counts[SEPTEMBER].le(0.80 * incident_base_mean)
    )
    recovery_hits = counts[FOLLOWUP].ge(0.90 * incident_base_mean, axis=0)
    recovery = np.select([eligible & recovery_hits.any(axis=1), eligible], ["recovered", "not_recovered"],
                         default="not_eligible")
    salary = history["salary_received"][baseline + recent].astype(bool)
    first, middle, latest = recent
    salary_absent = ~salary[recent]
    successive_absence = salary_absent[middle] & (salary_absent[first] | salary_absent[latest])
    flows = history["monthly_inflow"]
    inflow = flows[recent].sum(axis=1)
    balances = history["ending_balance"]
    attempts = history["app_attempts"]
    failures = history["app_failures"]
    center = np.arange(6) - 2.5
    trend = counts[window[-6:]].mul(center, axis=1).sum(axis=1) / np.square(center).sum()

    features = profiles.set_index("customer_id").reindex(history.index).assign(
        as_of_date=cutoff.date().isoformat(),
        login_months_baseline=baseline_login_months,
        login_months_3m=recent_login_months,
        recency_days=(cutoff - history["last_txn_date"][window].max(axis=1)).dt.days,
        transaction_count_3m=recent_counts,
        transaction_amount_3m=amounts,
        avg_transaction_value_3m=ratio(amounts, recent_counts),
        transaction_count_1m=counts[latest],
        transaction_trend_6m=trend,
        inactive_months_3m=counts[recent].eq(0).sum(axis=1),
        transaction_change=ratio(recent_counts, base_counts) - 1,
        login_change=login_change.where(baseline_login_months.ge(2) & recent_login_months.ge(2)),
        app_share_3m=app_share,
        app_share_change=app_share - base_app_share,
        incident_failure_rate=ratio(failures[SEPTEMBER], attempts[SEPTEMBER]),
        app_failure_rate_3m=ratio(failures[recent].sum(axis=1), attempts[recent].sum(axis=1)),
        tickets_opened_3m=history["tickets_opened"][recent].sum(axis=1),
        unresolved_issues=history["tickets_open_eom"][latest],
        recovery_status=recovery,
        monthly_inflow_sum_3m=inflow,
        inflow_change=ratio(inflow, flows[baseline].sum(axis=1)) - 1,
        avg_ending_balance_3m=balances[recent].mean(axis=1),
        ending_balance_delta=balances[latest] - balances[baseline[-1]],
        salary_loss_flag=successive_absence.astype("Int64").where(salary[baseline].sum(axis=1).ge(2)),
    )
    return features.reset_index()[list(DEFINITIONS)]


def write_dictionary(features, output):
    lines = [
        "# Customer Feature Dictionary", "",
        f"The snapshot contains {len(features):,} customers as of {CUTOFF}. "
        "It joins the complete, unique cleaned monthly grids to the Kaggle profile fields listed below.", "",
        "Ratios use fractions. Zero denominators and undefined values are written as blank CSV cells. "
        "An observed zero login count contributes to coverage and averages. "
        "The snapshot preserves missingness for downstream train-only preprocessing.", "",
        "| Column | Definition | Missing rows |", "| --- | --- | ---: |",
    ]
    lines.extend(f"| `{name}` | {description} | {features[name].isna().sum():,} |"
                 for name, description in DEFINITIONS.items())
    output.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data" / "clean")
    parser.add_argument("--profiles", "--kaggle", dest="profiles", type=Path,
                        default=ROOT / "data" / "Bank Customer Churn Prediction.csv")
    parser.add_argument("--output-dir", type=Path, default=Path(__file__).resolve().parent / "output")
    args = parser.parse_args()
    features = build_features(
        pd.read_csv(args.input_dir / "synthetic_transactions_monthly.csv", usecols=TRANSACTION_FIELDS),
        pd.read_csv(args.input_dir / "synthetic_behavior_monthly.csv", usecols=BEHAVIOR_FIELDS),
        pd.read_csv(args.profiles, usecols=PROFILE_FIELDS),
    )
    args.output_dir.mkdir(parents=True, exist_ok=True)
    path = args.output_dir / "customer_features.csv"
    features.to_csv(path, index=False)
    write_dictionary(features, args.output_dir / "FEATURE_DICTIONARY.md")
    print(f"Wrote {len(features):,} customer feature rows to {path}")


if __name__ == "__main__":
    main()
