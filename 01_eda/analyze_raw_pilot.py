"""Analyze channel switching, recovery, Silent Churn and data quality."""

import argparse
from io import BytesIO
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator, PercentFormatter


ROOT = Path(__file__).resolve().parents[1]
KEY = ["customer_id", "month"]
BASELINE = ["2024-06", "2024-07", "2024-08"]
INCIDENT = "2024-09"
FOLLOWUP = ["2024-10", "2024-11", "2024-12"]
CASH_FIELDS = {"monthly_inflow", "monthly_outflow", "ending_balance", "salary_received"}
NOT_RECOVERED = "Chưa đạt"
LOGIN_FLAG = "app_logins_missing"
COHORTS = {True: "Chịu sự cố", False: "Đối chiếu"}
COLORS = {True: "#136768", False: "#775126"}
VOLUME = {"app_txn": "Giao dịch app", "other_txn": "Giao dịch ATM và chi nhánh", "txn_count": "Tổng giao dịch"}


def transaction_snapshot(transactions, exposed_ids, duplicate_count):
    october = transactions.loc[transactions.month.eq(FOLLOWUP[0])]
    return {
        "Số dòng giao dịch": len(transactions),
        "Dòng giao dịch sao chép hoàn toàn": duplicate_count,
        "Tổng lượt giao dịch tháng 10, toàn bộ khách": october.txn_count.sum(),
        "Tổng lượt giao dịch tháng 10, nhóm chịu sự cố": october.loc[october.customer_id.isin(exposed_ids), "txn_count"].sum(),
    }


def load_monthly_data(input_dir, customers_path, *, allow_replay):
    transaction_csv = (input_dir / "synthetic_transactions_monthly.csv").read_bytes()
    raw_transactions = pd.read_csv(BytesIO(transaction_csv))
    # Preserve CSV field values during replay detection, as in the cleaner.
    duplicate = pd.read_csv(BytesIO(transaction_csv), dtype="string", keep_default_na=False).duplicated()
    behavior = pd.read_csv(input_dir / "synthetic_behavior_monthly.csv")
    if duplicate.any() and not allow_replay:
        raise ValueError("The clean transaction input contains exact duplicates.")
    exposed_ids = behavior.loc[behavior.app_incident_exposed, "customer_id"].unique()
    transactions = raw_transactions.loc[~duplicate]
    snapshots = (
        transaction_snapshot(raw_transactions, exposed_ids, duplicate.sum()),
        transaction_snapshot(transactions, exposed_ids, 0),
    )
    data = transactions.merge(behavior, on=KEY, how="outer", validate="one_to_one", indicator=True)
    if not data["_merge"].eq("both").all():
        raise ValueError("Transaction and behavior CSVs must have the same customer-month keys.")
    if not data.app_attempts.eq(data.app_txn + data.app_failures).all():
        raise ValueError("App attempts must reconcile with app successes and failures.")
    customers = pd.read_csv(customers_path, usecols=["customer_id", "country"])
    data = data.drop(columns="_merge").merge(customers, on="customer_id", how="left", validate="many_to_one")
    if data.country.isna().any():
        raise ValueError("Every pilot customer must have a country in the Kaggle profile.")
    if CASH_FIELDS.intersection(data.columns) and not CASH_FIELDS.issubset(data.columns):
        raise ValueError("Silent Churn requires all four cash-flow columns.")
    data["other_txn"] = data.atm_txn + data.branch_txn
    return data, snapshots


def summarize_behavior(data):
    baseline = (
        data.loc[data.month.isin(BASELINE)]
        .groupby("customer_id")[list(VOLUME)]
        .mean()
        .add_prefix("base_")
    )
    september = data.loc[data.month.eq(INCIDENT)].set_index("customer_id").join(baseline)
    eligible = september.loc[
        september.base_txn_count.ge(5) & september.base_app_txn.ge(0.50 * september.base_txn_count)
    ].copy()
    eligible["app_drop"] = eligible.app_txn.le(0.75 * eligible.base_app_txn)
    eligible["switched"] = (
        eligible.app_drop
        & eligible.other_txn.gt(eligible.base_other_txn)
        & eligible.txn_count.ge(0.90 * eligible.base_txn_count)
    )
    eligible["total_drop"] = eligible.txn_count.le(0.80 * eligible.base_txn_count)

    recovering = eligible.loc[eligible.app_incident_exposed & eligible.total_drop]
    followup = (
        data.loc[data.customer_id.isin(recovering.index) & data.month.isin(FOLLOWUP)]
        .pivot(index="customer_id", columns="month", values="txn_count")
        .reindex(index=recovering.index, columns=FOLLOWUP)
    )
    if followup.isna().any().any():
        raise ValueError("All customers in the recovery cohort must have October–December observations.")
    hit = followup.ge(0.90 * recovering.base_txn_count, axis=0)
    first_hit = hit.idxmax(axis=1).where(hit.any(axis=1), NOT_RECOVERED)
    backlog = recovering.tickets_open_eom.gt(0)
    recovery = (
        pd.crosstab(backlog, first_hit)
        .reindex(index=[False, True], columns=[*FOLLOWUP, NOT_RECOVERED], fill_value=0)
    )

    monthly = (
        data.loc[data.customer_id.isin(eligible.index)]
        .groupby(["app_incident_exposed", "month"])
        .agg(
            app_txn=("app_txn", "mean"), other_txn=("other_txn", "mean"), txn_count=("txn_count", "mean"),
            failures=("app_failures", "sum"), attempts=("app_attempts", "sum"),
        )
    )
    monthly["failure_rate"] = monthly.failures.div(monthly.attempts.where(monthly.attempts.gt(0)))
    return eligible, recovery, monthly


def summarize_coverage(data):
    return (
        data.assign(
            missing=data.app_logins.isna(),
            missing_with_app=data.app_logins.isna() & data.app_txn.gt(0),
        )
        .groupby(["month", "country"])
        .agg(
            missing=("missing", "sum"), rows=("customer_id", "size"),
            missing_with_app=("missing_with_app", "sum"),
        )
        .assign(missing_rate=lambda frame: frame.missing / frame.rows)
    )


def summarize_silent_churn(data):
    baseline = data.loc[data.month.isin(BASELINE)].assign(has_inflow=lambda rows: rows.monthly_inflow.gt(0))
    baseline = baseline.groupby("customer_id").agg(
        logins=("app_logins", "mean"), inflow=("monthly_inflow", "mean"), login_months=("app_logins", "count"),
        inflow_months=("has_inflow", "sum"), salary_months=("salary_received", "sum"),
        app_incident_exposed=("app_incident_exposed", "first"),
    )
    eligible = baseline.loc[baseline.login_months.ge(2) & baseline.logins.gt(0) & baseline.inflow_months.ge(2)].copy()
    normalized = data.merge(eligible[["logins", "inflow"]], on="customer_id", how="inner", validate="many_to_one")
    normalized["login_ratio"] = normalized.app_logins / normalized.logins
    normalized["inflow_ratio"] = normalized.monthly_inflow / normalized.inflow
    followup = normalized.loc[normalized.month.isin(FOLLOWUP)].copy()
    followup["qualifies"] = followup.login_ratio.round(12).ge(0.90) & followup.inflow_ratio.round(12).le(0.60)
    followup["no_salary"] = followup.salary_received.eq(False)
    for marker, field in [("silent_churn", "qualifies"), ("salary_lost", "no_salary")]:
        months = followup.pivot(index="customer_id", columns="month", values=field)
        months = months.reindex(index=eligible.index, columns=FOLLOWUP).eq(True)
        eligible[marker] = (months[FOLLOWUP[0]] & months[FOLLOWUP[1]]) | (months[FOLLOWUP[1]] & months[FOLLOWUP[2]])
    selected = eligible.index[eligible.silent_churn]
    trend = normalized.loc[normalized.customer_id.isin(selected)].groupby("month")[["login_ratio", "inflow_ratio"]].mean()
    return eligible, trend


def save_silent_churn_chart(trend, path):
    fig, ax = plt.subplots(figsize=(9, 4.6), layout="constrained")
    if trend.empty:
        ax.text(0.5, 0.5, "Không có khách đạt tiêu chí trong lần mô phỏng này", ha="center", transform=ax.transAxes)
    else:
        months = trend.index.str[-2:].astype(int)
        ax.plot(months, trend.login_ratio, marker="o", color="#136768", label="Lượt đăng nhập")
        ax.plot(months, trend.inflow_ratio, marker="o", color="#775126", label="Dòng tiền vào")
        ax.legend(frameon=False)
    ax.axhline(1, color="#849096", linewidth=0.8)
    ax.axvline(9, color="#849096", linestyle="--", linewidth=1)
    ax.set(title="Đăng nhập và dòng tiền ở khách có dấu hiệu Silent Churn",
           xlabel="Tháng, 2024", ylabel="Tỷ lệ so với mốc tháng 6–8", xticks=range(1, 13))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", alpha=0.2)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_channel_chart(monthly, path):
    fig, axes = plt.subplots(2, 2, figsize=(11, 6.8), layout="constrained")
    for ax, (metric, title) in zip(axes.flat, {**VOLUME, "failure_rate": "Tỷ lệ giao dịch app lỗi"}.items()):
        for exposed, group in monthly.groupby(level=0):
            values = group.droplevel(0)[metric]
            if metric != "failure_rate":
                baseline_value = values.reindex(BASELINE).mean()
                values = values / baseline_value if baseline_value else values * float("nan")
            months = values.index.str[-2:].astype(int)
            ax.plot(months, values, marker="o", ms=3.5, color=COLORS[exposed], label=COHORTS[exposed])
        ax.axvline(9, color="#849096", linestyle="--", linewidth=1)
        if metric != "failure_rate":
            ax.axhline(1, color="#849096", linewidth=0.8, alpha=0.55)
        ax.set(title=title, xticks=range(1, 13), xlabel="Tháng, 2024")
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        ax.grid(axis="y", alpha=0.2)
    if not monthly.empty:
        axes[0, 0].legend(loc="best", frameon=False)
    fig.suptitle("Giao dịch quanh sự cố app tháng 9", fontsize=15, fontweight="bold")
    fig.supxlabel("Khối lượng so với trung bình tháng 6–8 của mỗi nhóm. Tỷ lệ lỗi tính trên số lần thử app.", fontsize=10)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_recovery_chart(recovery, path):
    shares = recovery.div(recovery.sum(axis=1).where(lambda size: size.gt(0)), axis=0).T
    shares.columns = [
        f"Không có yêu cầu tồn (n={count(recovery.loc[False].sum())})",
        f"Còn yêu cầu tồn (n={count(recovery.loc[True].sum())})",
    ]
    shares.index = ["Tháng 10", "Tháng 11", "Tháng 12", NOT_RECOVERED]
    fig, ax = plt.subplots(figsize=(8, 4.4), layout="constrained")
    shares.plot.bar(ax=ax, color=["#136768", "#bb693a"], rot=0, width=0.72)
    ax.set(
        title="Tháng đầu tiên tổng giao dịch trở lại ít nhất 90% mức trước sự cố",
        xlabel="Tháng hồi phục", ylabel="Tỷ trọng trong nhóm",
    )
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.legend(title="Tình trạng hỗ trợ cuối tháng 9", frameon=False)
    ax.grid(axis="y", alpha=0.2)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def save_coverage_chart(coverage, path):
    fig, ax = plt.subplots(figsize=(8, 3.8), layout="constrained")
    for country, group in coverage.groupby(level="country"):
        values = group.droplevel("country").missing_rate
        ax.plot(values.index.str[-2:].astype(int), values, marker="o", ms=4, label=country)
    ax.set(title="Dòng thiếu số lượt đăng nhập theo tháng và quốc gia", xticks=range(1, 13), xlabel="Tháng, 2024")
    ax.yaxis.set_major_locator(MultipleLocator(0.05))
    ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))
    ax.grid(axis="y", alpha=0.2)
    ax.legend(frameon=False)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def count(value):
    return f"{value:,}".replace(",", ".")


def percentage(rate):
    return f"{rate:.1%}".replace(".", ",") if pd.notna(rate) else "NA"


def share(numerator, denominator):
    rate = numerator / denominator if denominator else float("nan")
    return f"{count(numerator)}/{count(denominator)} ({percentage(rate)})"


def table_row(values):
    return "| " + " | ".join(map(str, values)) + " |"


def replay_report(before, after, *, compared):
    header = "Bản sạch" if compared else "Sau khi loại bản sao trong bản đọc"
    metrics = "\n".join(table_row([label, count(value), count(after[label])]) for label, value in before.items())
    volume_labels = [label for label in before if label.startswith("Tổng lượt")]
    inflation = [percentage((before[label] - after[label]) / after[label]) if after[label] else "NA" for label in volume_labels]
    difference_note = (
        f"Chênh lệch tổng lượt tháng 10 giữa bản thô và bản sau loại trùng là **{inflation[0]}** trên toàn bộ khách và **{inflation[1]}** trong nhóm chịu sự cố, tính trên tổng sau loại trùng."
        if before["Dòng giao dịch sao chép hoàn toàn"] > 0 else
        "Bản giao dịch thô có một dòng cho mỗi khóa trong phép đối chiếu này."
    )
    return f"""## Ảnh hưởng của dòng giao dịch sao chép

| Chỉ số | Bản thô | {header} |
|---|---:|---:|
{metrics}

{difference_note}
Các chỉ số hành vi bên dưới dùng bản đọc có một dòng mỗi khách hàng–tháng ở cả hai bảng trước khi nối.

"""


def silent_churn_report(eligible):
    rows = []
    for exposed, label in COHORTS.items():
        group = eligible.loc[eligible.app_incident_exposed.eq(exposed)]
        salary_group = group.loc[group.salary_months.ge(2)]
        rows.append(table_row([
            label, count(len(group)), share(group.silent_churn.sum(), len(group)),
            share(salary_group.salary_lost.sum(), len(salary_group)),
        ]))
    return f"""## 4. Dấu hiệu Silent Churn

Mốc cá nhân là trung bình tháng 6–8, với ít nhất hai tháng quan sát được lượt đăng nhập, mức đăng nhập nền dương và dòng tiền vào trong ít nhất hai tháng.
Khách có dấu hiệu Silent Churn khi hai tháng liên tiếp trong tháng 10–12 có lượt đăng nhập đạt ít nhất 90% mốc và dòng tiền vào còn tối đa 60%.
Cột cuối đo hai tháng liên tiếp vắng khoản lương trong số khách đủ điều kiện đã nhận lương ít nhất hai tháng ở kỳ nền.

| Nhóm | Khách đủ điều kiện | Có dấu hiệu Silent Churn | Vắng khoản lương định kỳ |
|---|---:|---:|---:|
{chr(10).join(rows)}

![Đăng nhập và dòng tiền của khách có dấu hiệu Silent Churn](silent_churn.png)

Biểu đồ lấy trung bình tỷ lệ so với mốc của từng khách được gắn dấu hiệu. Dòng tiền và khoản nhận lương là tín hiệu mô phỏng về mức sử dụng ngân hàng chính.

"""


def compare_metrics(analysis, flagged):
    eligible, recovery, monthly, coverage = analysis
    metrics = {"Khách đủ điều kiện": count(len(eligible))}
    for exposed, label in COHORTS.items():
        cohort = eligible.loc[eligible.app_incident_exposed.eq(exposed)]
        metrics[f"Khách đủ điều kiện, nhóm {label.lower()}"] = count(len(cohort))
        metrics[f"Đổi kênh, nhóm {label.lower()}"] = share(cohort.switched.sum(), len(cohort))
    totals = recovery.sum()
    metrics["Khách chịu sự cố giảm giao dịch mạnh"] = count(totals.sum())
    for month in FOLLOWUP:
        metrics[f"Phục hồi lần đầu trong tháng {int(month[-2:])}"] = count(totals[month])
    metrics["Chưa đạt ngưỡng phục hồi đến hết tháng 12"] = share(totals[NOT_RECOVERED], totals.sum())
    metrics["Tỷ lệ lỗi app tháng 9, nhóm chịu sự cố"] = percentage(monthly.failure_rate.get((True, INCIDENT)))
    metrics["Tỷ lệ lỗi app tháng 10, nhóm chịu sự cố"] = percentage(monthly.failure_rate.get((True, FOLLOWUP[0])))
    missing = coverage.missing.sum()
    rows = coverage.rows.sum()
    metrics["Lượt đăng nhập thiếu"] = count(missing)
    metrics["Độ phủ dữ liệu đăng nhập"] = share(rows - missing, rows)
    metrics["Cờ đăng nhập thiếu"] = count(flagged)
    return metrics


def make_comparison(before, after, before_flags, after_flags):
    before_metrics = compare_metrics(before, before_flags)
    after_metrics = compare_metrics(after, after_flags)
    rows = "\n".join(table_row([label, value, after_metrics[label]]) for label, value in before_metrics.items())
    cohorts = ["app_incident_exposed", "app_drop", "switched", "total_drop"]
    same_cohorts = before[0][cohorts].sort_index().equals(after[0][cohorts].sort_index())
    same_summaries = all(left.equals(right) for left, right in zip(before[1:], after[1:]))
    summary = (
        "Danh sách khách trong từng nhóm, kết quả đổi kênh, bảng phục hồi, chuỗi giao dịch và độ phủ theo tháng, quốc gia đều khớp."
        if same_cohorts and same_summaries else
        "Có khác biệt trong nhóm khách, bảng phục hồi, chuỗi giao dịch hoặc độ phủ. Cần đối chiếu các giá trị đầu vào trước khi diễn giải."
    )
    return f"""## Đối chiếu trước–sau

Hai lần phân tích dùng cùng mốc tháng 6–8 và cùng quy tắc xác định đổi kênh và phục hồi.

| Chỉ số | Bản thô | Bản sạch |
|---|---:|---:|
{rows}

{summary}

"""


def make_report(data, eligible, recovery, monthly, coverage, comparison="", replay="", silent=""):
    cohorts = [eligible.loc[eligible.app_incident_exposed.eq(exposed)] for exposed in COHORTS]
    channel_rows = [
        table_row(["Số khách đủ điều kiện", *[count(len(group)) for group in cohorts]]),
        *[
            table_row([label, *[share(group[metric].sum(), len(group)) for group in cohorts]])
            for metric, label in (
                ("app_drop", "Giao dịch app giảm ít nhất 25%"),
                ("switched", "Đổi kênh và giữ tổng giao dịch"),
                ("total_drop", "Tổng giao dịch giảm ít nhất 20%"),
            )
        ],
    ]
    switch_exposed, switch_control = [share(group.switched.sum(), len(group)) for group in cohorts]
    september_rates = [percentage(monthly.failure_rate.get((group, INCIDENT))) for group in COHORTS]
    october_exposed_rate = percentage(monthly.failure_rate.get((True, FOLLOWUP[0])))

    recovery_rows = []
    for label, row in [
        ("Không có yêu cầu tồn", recovery.loc[False]),
        ("Còn yêu cầu tồn", recovery.loc[True]),
        ("Tổng", recovery.sum()),
    ]:
        recovery_rows.append(table_row([label, count(row.sum()), *map(count, row)]))
    total_recovery = recovery.sum()
    unrecovered = share(total_recovery[NOT_RECOVERED], total_recovery.sum())
    kept_backlog, cleared_backlog = [
        share(recovery.loc[flag, NOT_RECOVERED], recovery.loc[flag].sum()) for flag in (True, False)
    ]
    october_with_backlog, october_without_backlog = [
        share(recovery.loc[flag, FOLLOWUP[0]], recovery.loc[flag].sum()) for flag in (True, False)
    ]

    coverage_rows = [
        table_row([
            row.month, row.country, count(row.missing), count(row.rows),
            percentage(row.missing_rate), count(row.missing_with_app),
        ])
        for row in coverage.loc[coverage.missing.gt(0)].reset_index().itertuples(index=False)
    ]
    if not coverage_rows:
        coverage_rows = [table_row(["Tất cả", "Tất cả", 0, count(len(data)), "0,0%", 0])]

    title = "EDA trước và sau làm sạch dữ liệu sự cố app" if comparison else "EDA trên dữ liệu thô của bản thử sự cố app"
    source = (
        "Phần chi tiết dưới đây dùng hai CSV sạch và quốc gia trong hồ sơ Kaggle. Lượt đăng nhập thiếu được giữ ở trạng thái thiếu và có cờ."
        if comparison else
        "Nguồn gồm hai CSV thô và quốc gia trong hồ sơ Kaggle. Lượt đăng nhập thiếu được giữ ở trạng thái thiếu."
    )
    coverage_note = "Cờ trong bản sạch giúp nhận diện các dòng thiếu khi tính chỉ số đăng nhập." if comparison else (
        "Giữ phép đối chiếu này làm mốc cho bước cleaning."
    )
    return f"""# {title}

Phân tích {count(len(data))} dòng khách hàng–tháng của {count(data.customer_id.nunique())} khách.
{source}

{replay}{comparison}## 1. Chuyển kênh trong tháng 9

Nhóm phân tích có trung bình ít nhất 5 giao dịch mỗi tháng trong tháng 6–8, với ít nhất 50% qua app.
Một khách được ghi nhận có dấu hiệu đổi kênh khi lượt app giảm ít nhất 25%, lượt ATM và chi nhánh tăng, và tổng giao dịch tháng 9 đạt ít nhất 90% mốc của chính khách đó.

| Chỉ số tháng 9 | Chịu sự cố | Đối chiếu |
|---|---:|---:|
{chr(10).join(channel_rows)}

Trong tháng 9, tỷ lệ thất bại trên số lần thử app là **{september_rates[0]}** ở nhóm chịu sự cố và **{september_rates[1]}** ở nhóm đối chiếu.
Dấu hiệu đổi kênh với tổng giao dịch được giữ xuất hiện ở **{switch_exposed}** khách chịu sự cố và **{switch_control}** khách đối chiếu.
Tỷ lệ ở nhóm đối chiếu cho thấy dao động thông thường cũng có thể thỏa quy tắc nhận diện.

![Giao dịch theo kênh quanh sự cố app](channels.png)

## 2. Phục hồi sau sự cố

Xét khách thuộc nhóm chịu sự cố có tổng giao dịch tháng 9 giảm ít nhất 20% so với mốc cá nhân.
Tháng phục hồi là tháng đầu tiên từ tháng 10 đến tháng 12 có tổng giao dịch đạt ít nhất 90% mốc. Chỉ số này đo lần đầu vượt ngưỡng.

| Tình trạng hỗ trợ cuối tháng 9 | Số khách | Tháng 10 | Tháng 11 | Tháng 12 | Chưa đạt đến hết tháng 12 |
|---|---:|---:|---:|---:|---:|
{chr(10).join(recovery_rows)}

Tỷ lệ lỗi app của nhóm chịu sự cố lần lượt là **{september_rates[0]}** trong tháng 9 và **{october_exposed_rate}** trong tháng 10.
Trong nhóm đã giảm giao dịch mạnh, **{unrecovered}** chưa từng đạt lại ngưỡng đến hết tháng 12.
Trong tháng 10, tỷ lệ lần đầu phục hồi là **{october_with_backlog}** ở khách còn yêu cầu tồn và **{october_without_backlog}** ở khách không có yêu cầu tồn cuối tháng 9.
Đến hết tháng 12, tỷ lệ chưa từng phục hồi ở hai nhóm lần lượt là **{kept_backlog}** và **{cleared_backlog}**.
So sánh này mô tả liên hệ trong kịch bản, vì tình trạng hỗ trợ và mức giảm giao dịch đều có thể phản ánh mức độ ảnh hưởng ban đầu.

![Tháng đầu tiên phục hồi theo tình trạng hỗ trợ](recovery.png)

## 3. Khoảng trống ghi nhận lượt đăng nhập

| Tháng | Quốc gia | Dòng thiếu | Tổng dòng | Tỷ lệ thiếu | Dòng thiếu vẫn có giao dịch app |
|---|---|---:|---:|---:|---:|---:|
{chr(10).join(coverage_rows)}

Nếu tháng và quốc gia có nhiều lượt đăng nhập thiếu nhưng vẫn ghi nhận giao dịch app, biểu đồ đăng nhập chịu ảnh hưởng của độ phủ dữ liệu.
{coverage_note}

![Tỷ lệ thiếu lượt đăng nhập theo tháng và quốc gia](login_coverage.png)

{silent}Các tỷ lệ phản ánh dữ liệu mô phỏng. So sánh giữa hai nhóm giúp đọc kết quả quanh sự cố trong kịch bản này.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--customers", type=Path, default=ROOT / "data" / "Bank Customer Churn Prediction.csv")
    parser.add_argument("--compare-with", type=Path, help="Directory containing the cleaned monthly CSVs.")
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()

    data, (raw_snapshot, unique_snapshot) = load_monthly_data(args.input_dir, args.customers, allow_replay=True)
    analysis = (*summarize_behavior(data), summarize_coverage(data))
    silent = summarize_silent_churn(data) if CASH_FIELDS.issubset(data.columns) else None
    replay = replay_report(raw_snapshot, unique_snapshot, compared=False) if raw_snapshot != unique_snapshot or silent is not None else ""
    comparison = ""
    output = args.output_dir or Path(__file__).resolve().parent / "pilot"
    filename = "EDA_RAW.md"
    if args.compare_with is not None:
        clean, (clean_snapshot, _) = load_monthly_data(args.compare_with, args.customers, allow_replay=False)
        flag = clean.get(LOGIN_FLAG)
        if flag is None or not flag.equals(clean.app_logins.isna()):
            parser.error(f"The clean input must have a boolean {LOGIN_FLAG} flag matching missing logins.")
        clean_analysis = (*summarize_behavior(clean), summarize_coverage(clean))
        before_flags = data[LOGIN_FLAG].sum() if LOGIN_FLAG in data.columns else 0
        comparison = make_comparison(analysis, clean_analysis, before_flags, flag.sum())
        clean_silent = summarize_silent_churn(clean) if CASH_FIELDS.issubset(clean.columns) else None
        if (silent is None) != (clean_silent is None):
            parser.error("The raw and clean inputs must use the same cash-flow schema.")
        if silent is not None:
            labels_match = silent[0].sort_index().equals(clean_silent[0].sort_index())
            trend_matches = silent[1].equals(clean_silent[1])
            comparison += (
                "Nhóm Silent Churn và chuỗi đăng nhập, dòng tiền cũng khớp trước–sau.\n\n"
                if labels_match and trend_matches else
                "Kết quả Silent Churn có chênh lệch giữa bản thô và bản sạch.\n\n"
            )
        silent = clean_silent
        if raw_snapshot != unique_snapshot or silent is not None:
            replay = replay_report(raw_snapshot, clean_snapshot, compared=True)
        data, analysis = clean, clean_analysis
        output = args.output_dir or ROOT / "02_data_cleaning" / "eda"
        filename = "EDA_BEFORE_AFTER.md"

    eligible, recovery, monthly, coverage = analysis
    report = make_report(data, *analysis, comparison=comparison, replay=replay,
                         silent=silent_churn_report(silent[0]) if silent is not None else "")
    output.mkdir(parents=True, exist_ok=True)
    save_channel_chart(monthly, output / "channels.png")
    save_recovery_chart(recovery, output / "recovery.png")
    save_coverage_chart(coverage, output / "login_coverage.png")
    if silent is not None:
        save_silent_churn_chart(silent[1], output / "silent_churn.png")
    (output / filename).write_text(report, encoding="utf-8")
    mode = "Before/after" if comparison else "Raw"
    print(f"{mode} EDA: {len(eligible):,} eligible customers, {recovery.to_numpy().sum():,} in the recovery cohort.")


if __name__ == "__main__":
    main()
