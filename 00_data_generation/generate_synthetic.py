"""Generate the monthly app-incident pilot from Kaggle customer profiles."""

import argparse
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
MONTHS = pd.period_range("2024-01", "2024-12", freq="M")
INCIDENT = pd.Period("2024-09", freq="M")
TELEMETRY_GAP = "2024-07"
KEY = ["customer_id", "month"]
INPUT_COLUMNS = ["customer_id", "country", "age", "active_member", "products_number", "estimated_salary"]
CHANNELS = ["atm_txn", "app_txn", "branch_txn"]

# Profiles in order: switch channels, recover gradually, stay disengaged.
INCIDENT_RETRY = np.array([0.85, 0.25, 0.08])
POST_INCIDENT_CHANGE = np.array([
    [0.22, 0.28, 0.65],
    [0.14, 0.08, 0.55],
    [0.07, 0.00, 0.43],
])


def simulate(customers, rng):
    ids = customers.customer_id.to_numpy()
    size = len(customers)
    age = customers.age.to_numpy()
    active = customers.active_member.to_numpy()
    products = customers.products_number.to_numpy()
    salary = customers.estimated_salary.to_numpy()

    monthly_demand = 5 + 6 * active + 1.2 * products + np.clip(45 - age, 0, 25) * 0.15
    monthly_demand *= rng.lognormal(0, 0.38, size)
    low_use = rng.random(size) < np.where(active == 1, 0.07, 0.24)
    monthly_demand[low_use] *= 0.35
    seasonal = 1 + 0.12 * np.cos((np.arange(12) - 11) / 12 * 2 * np.pi)

    app_weight = np.clip(0.75 - (age - 18) * 0.009, 0.1, 0.8)
    atm_weight = 0.12 + (age - 18) * 0.003
    branch_weight = np.clip(1 - app_weight - atm_weight, 0.03, None)
    weights = np.column_stack([app_weight, atm_weight, branch_weight])
    weights *= rng.lognormal(0, 0.30, weights.shape)
    app_probability = weights[:, 0] / weights.sum(axis=1)
    atm_probability = weights[:, 1] / weights[:, 1:].sum(axis=1)
    avg_ticket = (40 + 0.5 * salary / 1000) * rng.lognormal(0, 0.35, size)

    exposed = np.zeros(size, dtype=bool)
    exposed[rng.choice(size, size=round(0.55 * size), replace=False)] = True
    response = rng.choice(3, size=size, p=[0.40, 0.35, 0.25])
    backlog = np.zeros(size, dtype=int)
    transaction_months = []
    behavior_months = []

    for index, period in enumerate(MONTHS):
        demand = rng.poisson(monthly_demand * seasonal[index] * rng.lognormal(0, 0.10, size))
        planned_app = rng.binomial(demand, app_probability)
        planned_other = demand - planned_app
        incident_now = exposed & (period == INCIDENT)

        app_attempts = planned_app
        if period > INCIDENT:
            later_month = period.ordinal - INCIDENT.ordinal - 1
            response_probability = POST_INCIDENT_CHANGE[later_month, response] * exposed
            diverted_or_skipped = rng.binomial(planned_app, response_probability)
            app_attempts = planned_app - diverted_or_skipped
            planned_other += diverted_or_skipped * (response == 0)

        app_failures = rng.binomial(app_attempts, np.where(incident_now, 0.45, 0.03))
        rerouted = rng.binomial(app_failures, np.where(incident_now, INCIDENT_RETRY[response], 0.15))
        app_success = app_attempts - app_failures
        other_success = planned_other + rerouted
        atm_success = rng.binomial(other_success, atm_probability)
        completed = app_success + other_success
        amount = np.round(completed * avg_ticket * rng.lognormal(0, 0.15, size), 2)

        # Sampling the maximum of N uniform days approximates the last of N transactions.
        last_day = np.ceil(
            period.days_in_month * rng.random(size) ** (1 / np.maximum(completed, 1))
        ).astype(int).clip(1, period.days_in_month)
        last_date = (period.start_time + pd.to_timedelta(last_day - 1, unit="D")).strftime(
            "%Y-%m-%d"
        ).to_numpy(dtype=object)
        last_date[completed == 0] = None

        logins = rng.poisson(0.2 + 2 * app_probability + 1.5 * app_attempts)
        opened = rng.binomial(app_failures, 0.25) + rng.poisson(0.07, size)
        closure_probability = np.where(incident_now, 0.38, 0.78)
        if period == INCIDENT + 1:
            closure_probability[exposed] = 0.60
        closed = rng.binomial(backlog + opened, closure_probability)
        backlog = backlog + opened - closed

        keys = {"customer_id": ids, "month": str(period)}
        transaction_months.append(pd.DataFrame({
            **keys, "txn_count": completed, "txn_amount": amount, "atm_txn": atm_success,
            "app_txn": app_success, "branch_txn": other_success - atm_success,
            "last_txn_date": last_date,
        }))
        behavior_months.append(pd.DataFrame({
            **keys, "app_incident_exposed": exposed, "app_attempts": app_attempts,
            "app_failures": app_failures, "app_logins": logins, "tickets_opened": opened,
            "tickets_closed": closed, "tickets_open_eom": backlog,
        }))

    transactions = pd.concat(transaction_months, ignore_index=True).sort_values(KEY, ignore_index=True)
    behavior = pd.concat(behavior_months, ignore_index=True).sort_values(KEY, ignore_index=True)
    return transactions, behavior


def inject_telemetry_gap(behavior, customers, rng):
    germany_ids = customers.loc[customers.country.eq("Germany"), "customer_id"]
    candidates = behavior.index[behavior.month.eq(TELEMETRY_GAP) & behavior.customer_id.isin(germany_ids)]
    missing = np.sort(rng.choice(candidates, size=round(0.20 * len(candidates)), replace=False))
    log = behavior.loc[missing, [*KEY, "app_logins"]].rename(columns={"app_logins": "original_value"})
    log = log.assign(column="app_logins", defect="missing_app_logins")
    behavior["app_logins"] = behavior.app_logins.astype("Int64")
    behavior.loc[missing, "app_logins"] = pd.NA
    return log.reset_index(drop=True)


def validate_pilot(transactions, behavior, expected_rows):
    if (
        len(transactions) != expected_rows
        or len(behavior) != expected_rows
        or transactions.duplicated(KEY).any()
        or not transactions[KEY].equals(behavior[KEY])
    ):
        raise ValueError("Expected one matching transaction and behavior row per customer-month.")
    if not transactions.txn_count.eq(transactions[CHANNELS].sum(axis=1)).all():
        raise ValueError("Successful transactions must equal the sum across channels.")
    if not behavior.app_attempts.eq(transactions.app_txn + behavior.app_failures).all():
        raise ValueError("App attempts must reconcile with app successes and failures.")
    starting_backlog = behavior.groupby("customer_id").tickets_open_eom.shift(fill_value=0)
    reconciled_backlog = starting_backlog + behavior.tickets_opened - behavior.tickets_closed
    if not reconciled_backlog.eq(behavior.tickets_open_eom).all():
        raise ValueError("Support backlog must reconcile between months.")


def publish_pilot(staging, output_dir):
    files = [file for file in staging.rglob("*") if file.is_file()]
    lock = output_dir.with_name(f".{output_dir.name}.publishing")
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise FileExistsError(f"Another publish is using {output_dir}.") from error

    try:
        targets = {source: output_dir / source.relative_to(staging) for source in files}
        backups = {}
        # Copy every existing artifact before replacing any. This also catches open-file locks.
        for source, target in targets.items():
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                backup = staging / ".backup" / source.relative_to(staging)
                backup.parent.mkdir(parents=True, exist_ok=True)
                copy2(target, backup)
                backups[target] = backup

        published = []
        try:
            for source, target in targets.items():
                source.replace(target)
                published.append(target)
        except OSError:
            for target in reversed(published):
                if target in backups:
                    backups[target].replace(target)
                else:
                    target.unlink()
            raise
    finally:
        lock.rmdir()


def write_pilot(output_dir, transactions, behavior, injection_log, seed):
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".pilot-", dir=output_dir.parent) as temporary:
        staging = Path(temporary)
        (staging / "raw").mkdir()
        (staging / "reference").mkdir()
        transactions.to_csv(staging / "raw" / "synthetic_transactions_monthly.csv", index=False)
        behavior.to_csv(staging / "raw" / "synthetic_behavior_monthly.csv", index=False)
        injection_log.to_csv(staging / "reference" / "injection_log.csv", index=False)
        (staging / "data_dictionary.md").write_text(
            DATA_DICTIONARY.format(seed=seed, customers=transactions.customer_id.nunique()), encoding="utf-8"
        )
        publish_pilot(staging, output_dir)


DATA_DICTIONARY = """# Từ điển dữ liệu giả lập sự cố app

Bản thử dùng seed {seed} và hồ sơ của {customers} khách hàng Kaggle. Kỳ quan sát từ 2024-01 đến 2024-12.
Mỗi bảng có một dòng cho mỗi cặp customer_id và month.

## Dữ liệu giao dịch

Tệp [synthetic_transactions_monthly.csv](raw/synthetic_transactions_monthly.csv).

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| customer_id | số nguyên | mã khách | Có trong Kaggle | Giữ nguyên khóa Kaggle. |
| month | văn bản | tháng | 2024-01 đến 2024-12 | Tháng quan sát, định dạng YYYY-MM. |
| txn_count | số nguyên | lượt | ≥ 0 | Tổng giao dịch thành công qua ba kênh. Nhu cầu nền phụ thuộc mức hoạt động, số sản phẩm, độ tuổi, dao động cá nhân và mùa vụ. Một phần khách có mức sử dụng thấp ổn định. |
| txn_amount | số thập phân | EUR | ≥ 0, bằng 0 nếu txn_count = 0 | Tổng lượt thành công nhân giá trị trung bình mỗi lượt giả lập từ thu nhập và độ biến thiên theo khách, theo tháng. |
| atm_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch ATM thành công. Tỷ trọng ATM trong giao dịch ngoài app phụ thuộc tuổi và dao động giữa khách. |
| app_txn | số nguyên | lượt | 0 đến txn_count | Số lượt thử trên app trừ số lượt thất bại. |
| branch_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch thành công ngoài app sau khi trừ phần qua ATM. |
| last_txn_date | ngày | ngày | Nằm trong month, để trống nếu txn_count = 0 | Lấy mẫu ngày cuối dựa trên số giao dịch thành công và số ngày trong tháng. |

## Dữ liệu hành vi

Tệp [synthetic_behavior_monthly.csv](raw/synthetic_behavior_monthly.csv).

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| customer_id | số nguyên | mã khách | Có trong Kaggle | Khóa nối với giao dịch và hồ sơ khách. |
| month | văn bản | tháng | 2024-01 đến 2024-12 | Tháng quan sát, định dạng YYYY-MM. |
| app_incident_exposed | boolean | cờ | True hoặc False | Chỉ định ngẫu nhiên 55% khách thuộc nhóm chịu sự cố tháng 9. Cờ nhóm được lặp lại cho cả năm để so sánh trước và sau. |
| app_attempts | số nguyên | lượt | ≥ 0 | Nhu cầu dùng app dựa trên tỷ trọng app của khách. Sau sự cố, lượt dự kiến có thể được chuyển kênh hoặc tạm hoãn. |
| app_failures | số nguyên | lượt | 0 đến app_attempts | Xác suất lỗi mỗi lượt là 3% trong điều kiện thường và 45% trong tháng 9 ở nhóm chịu sự cố. Một phần lượt lỗi được thực hiện lại thành công ngoài app. |
| app_logins | số nguyên có thể trống | lượt | ≥ 0 hoặc trống nếu thiếu số liệu | Sinh theo số lượt thử giao dịch và mức ưa thích app. Mô phỏng thiếu dữ liệu ở 20% khách tại Đức trong tháng 7. |
| tickets_opened | số nguyên | yêu cầu | ≥ 0 | Kết hợp yêu cầu nền và xác suất phát sinh yêu cầu sau giao dịch app thất bại. |
| tickets_closed | số nguyên | yêu cầu | 0 đến tồn đầu tháng + tickets_opened | Xác suất xử lý là 78% trong điều kiện thường, 38% trong tháng 9 và 60% trong tháng 10 đối với nhóm chịu sự cố. |
| tickets_open_eom | số nguyên | yêu cầu | ≥ 0 | Tồn đầu tháng cộng mở mới, trừ đã xử lý. Tháng 1 khởi tạo tồn bằng 0. |

## Giả định của kịch bản

- Xác suất phản ứng của khách chịu sự cố là 40% chuyển kênh, 35% phục hồi dần và 25% giảm kéo dài.
  Trong tháng 9, xác suất thực hiện lại một giao dịch app thất bại ở kênh khác lần lượt là 85%, 25% và 8%.
  Trong tháng 10–12, nhóm chuyển kênh chuyển lần lượt 22%, 14% và 7% nhu cầu app sang kênh khác.
  Hai nhóm còn lại tạm hoãn lần lượt 28%/8%/0% và 65%/55%/43% nhu cầu app.
- Nhu cầu và hành vi được sinh từ hồ sơ khách và kịch bản. Nhãn Kaggle dành cho phân tích sau khi sinh dữ liệu.
- [Nhật ký lỗi ghi nhận](reference/injection_log.csv) lưu khóa, tên trường, loại lỗi và giá trị gốc của các ô đã bị làm trống.
  Hai bảng trong thư mục raw phản ánh dữ liệu quan sát được.
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data" / "Bank Customer Churn Prediction.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    customers = pd.read_csv(args.input, usecols=INPUT_COLUMNS).sort_values("customer_id").reset_index(drop=True)
    if customers.empty or customers.isna().any().any() or customers.customer_id.duplicated().any():
        parser.error("The Kaggle input must have one complete row per customer ID.")
    rng = np.random.default_rng(args.seed)
    transactions, behavior = simulate(customers, rng)
    injection_log = inject_telemetry_gap(behavior, customers, rng)
    validate_pilot(transactions, behavior, len(customers) * len(MONTHS))
    write_pilot(args.output_dir, transactions, behavior, injection_log, args.seed)
    print(f"Pilot seed {args.seed}: {len(transactions):,} rows per raw table, {len(injection_log)} missing login values.")


if __name__ == "__main__":
    main()
