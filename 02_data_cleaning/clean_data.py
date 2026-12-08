"""Validate monthly pilot CSVs and flag missing app logins without imputing values."""

import argparse
from io import BytesIO
from pathlib import Path
from shutil import copy2
from tempfile import TemporaryDirectory

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
KEY = ["customer_id", "month"]
MONTHS = pd.period_range("2024-01", "2024-12", freq="M").astype(str)
TRANSACTIONS = "synthetic_transactions_monthly.csv"
BEHAVIOR = "synthetic_behavior_monthly.csv"
FLAG = "app_logins_missing"
CHANNELS = ["atm_txn", "app_txn", "branch_txn"]
TRANSACTION_COUNTS = ["txn_count", *CHANNELS]
BEHAVIOR_COUNTS = ["app_attempts", "app_failures", "app_logins", "tickets_opened", "tickets_closed", "tickets_open_eom"]
CSV_TEXT = {"dtype": "string", "keep_default_na": False}


def require_rows(frame, invalid, rule):
    broken = frame.loc[invalid.fillna(True), KEY]
    if not broken.empty:
        examples = ", ".join(f"{customer}/{month}" for customer, month in broken.head().itertuples(index=False, name=None))
        raise ValueError(f"{rule}. Invalid rows: {len(broken):,}. Example keys: {examples}.")


def validate_keys(frame, required, customer_ids, name):
    absent = sorted(set([*KEY, *required]).difference(frame.columns))
    if absent:
        raise ValueError(f"{name} is missing columns: {', '.join(absent)}.")
    require_rows(frame, frame.duplicated(KEY, keep=False), f"Duplicate customer-month key in {name}")
    require_rows(
        frame, ~frame.customer_id.isin(customer_ids) | ~frame.month.isin(MONTHS),
        f"Customer-month key outside the Kaggle IDs or 2024 in {name}",
    )
    # Valid and unique keys imply that a full-length table covers each month for each customer.
    if len(frame) != len(customer_ids) * len(MONTHS):
        expected = pd.MultiIndex.from_product([customer_ids, MONTHS], names=KEY)
        missing = expected.difference(pd.MultiIndex.from_frame(frame[KEY]))
        examples = ", ".join(f"{customer}/{month}" for customer, month in missing[:5])
        raise ValueError(f"{name} is missing {len(missing):,} customer-month keys. Examples: {examples}.")


def read_counts(frame, columns, nullable=None):
    counts = {}
    for column in columns:
        values = frame[column]
        is_integer = values.str.fullmatch(r"[0-9]+")
        valid = is_integer | values.eq("") if column == nullable else is_integer
        require_rows(frame, ~valid, f"{column} must contain non-negative integers")
        counts[column] = values.mask(values.eq(""), pd.NA).astype("Int64")
    return pd.DataFrame(counts, index=frame.index)


def prepare_clean_data(transactions, behavior, customer_ids):
    validate_keys(transactions, [*TRANSACTION_COUNTS, "txn_amount", "last_txn_date"], customer_ids, TRANSACTIONS)
    validate_keys(behavior, [*BEHAVIOR_COUNTS, "app_incident_exposed"], customer_ids, BEHAVIOR)
    tx_counts = read_counts(transactions, TRANSACTION_COUNTS)
    behavior_counts = read_counts(behavior, BEHAVIOR_COUNTS, nullable="app_logins")
    require_rows(
        transactions, tx_counts.txn_count.ne(tx_counts[CHANNELS].sum(axis=1)),
        "Transaction counts must equal the sum across channels",
    )

    no_transactions = tx_counts.txn_count.eq(0)
    amounts = pd.to_numeric(transactions.txn_amount, errors="coerce")
    require_rows(
        transactions, ~amounts.between(0, float("inf"), inclusive="left") | (no_transactions & amounts.ne(0)),
        "Transaction amounts must be finite and non-negative, and zero for months with no transactions",
    )

    dates = pd.to_datetime(transactions.last_txn_date, format="%Y-%m-%d", errors="coerce")
    valid_date = transactions.last_txn_date.str.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
    valid_date &= dates.dt.strftime("%Y-%m").eq(transactions.month)
    require_rows(
        transactions, (no_transactions & transactions.last_txn_date.ne("")) | (~no_transactions & ~valid_date),
        "Last transaction date must be blank with zero transactions or a valid date in the recorded month",
    )
    flag_valid = behavior.app_incident_exposed.isin(["True", "False"])
    flag_consistent = behavior.groupby("customer_id").app_incident_exposed.transform("nunique").eq(1)
    require_rows(behavior, ~(flag_valid & flag_consistent), "App incident group must be a stable boolean per customer")

    linked = (
        behavior[KEY].join(behavior_counts)
        .merge(transactions[KEY].assign(app_txn=tx_counts.app_txn), on=KEY, validate="one_to_one")
        .sort_values(KEY)
    )
    require_rows(
        linked, linked.app_attempts.ne(linked.app_txn + linked.app_failures),
        "App attempts must reconcile with app successes and failures",
    )
    opening = linked.groupby("customer_id").tickets_open_eom.shift(fill_value=0)
    require_rows(
        linked, linked.tickets_open_eom.ne(opening + linked.tickets_opened - linked.tickets_closed),
        "Support backlog must equal opening backlog plus opened minus closed tickets",
    )
    return behavior.assign(app_logins=behavior_counts.app_logins, app_logins_missing=behavior_counts.app_logins.isna())


def verify_login_gap(behavior, log_path):
    log = pd.read_csv(log_path, usecols=[*KEY, "column", "defect"], **CSV_TEXT)
    log = log.loc[log.column.eq("app_logins") & log.defect.eq("missing_app_logins")]
    require_rows(log, log.duplicated(KEY, keep=False), "Duplicate login key in the injection log")
    actual = pd.MultiIndex.from_frame(behavior.loc[behavior[FLAG], KEY])
    reference = pd.MultiIndex.from_frame(log[KEY])
    difference = actual.symmetric_difference(reference)
    if not difference.empty:
        examples = ", ".join(f"{customer}/{month}" for customer, month in difference[:5])
        raise ValueError(f"Login gap does not match the injection log at {len(difference):,} keys. Examples: {examples}.")


def quality_report(transactions, behavior):
    rows = f"{len(behavior):,}".replace(",", ".")
    flagged = f"{behavior[FLAG].sum():,}".replace(",", ".")
    zero_logins = f"{behavior.app_logins.eq(0).sum():,}".replace(",", ".")
    blank_dates = f"{transactions.last_txn_date.eq('').sum():,}".replace(",", ".")
    return f"""# Kiểm tra chất lượng dữ liệu trước–sau

Dữ liệu sau làm sạch giữ các giá trị quan sát được. Báo cáo này mô tả hai bảng: [giao dịch](synthetic_transactions_monthly.csv) và [hành vi](synthetic_behavior_monthly.csv).

| Chỉ số | Bản thô | Bản sạch |
|---|---:|---:|
| Dòng trong mỗi bảng | {rows} | {rows} |
| Khóa khách hàng–tháng thiếu hoặc trùng | 0 | 0 |
| Vi phạm định dạng, phạm vi hoặc đối soát | 0 | 0 |
| Lượt đăng nhập thiếu | {flagged} | {flagged} |
| Lượt đăng nhập quan sát bằng 0 | {zero_logins} | {zero_logins} |
| Ngày giao dịch trống hợp lệ khi có 0 giao dịch | {blank_dates} | {blank_dates} |
| Cờ đăng nhập thiếu trong bảng hành vi | Chưa có cột | {flagged} |

## Quy tắc xử lý

- Cột app_logins là số nguyên cho phép thiếu. CSV lưu NA dưới dạng ô trống. Cờ app_logins_missing là boolean, bằng True đúng tại các ô đó.
- Các tháng có 0 giao dịch giữ ngày giao dịch trống. Các ngày còn lại thuộc đúng tháng quan sát.
- Đã đối soát tổng giao dịch theo ba kênh, lượt thử app và tồn yêu cầu hỗ trợ.
- Danh sách khóa được gắn cờ khớp nhật ký lỗi. Nhật ký chỉ được đọc theo khóa, tên cột và loại lỗi để kiểm chứng.
"""


def publish_clean_data(staging, output):
    lock = output.with_name(f".{output.name}.publishing")
    try:
        lock.mkdir()
    except FileExistsError as error:
        raise FileExistsError(f"Another publish is using {output}.") from error

    try:
        output.mkdir(exist_ok=True)
        backup = staging / "backup"
        backup.mkdir()
        names = (TRANSACTIONS, BEHAVIOR, "QUALITY.md")
        for name in names:
            if (output / name).exists():
                copy2(output / name, backup / name)
        published = []
        try:
            for name in names:
                (staging / name).replace(output / name)
                published.append(name)
        except OSError:
            for name in reversed(published):
                previous = backup / name
                if previous.exists():
                    previous.replace(output / name)
                else:
                    (output / name).unlink()
            raise
    finally:
        lock.rmdir()


def write_clean_data(output, transaction_bytes, behavior, report):
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".clean-", dir=output.parent) as temporary:
        staging = Path(temporary)
        (staging / TRANSACTIONS).write_bytes(transaction_bytes)
        behavior.to_csv(staging / BEHAVIOR, index=False)
        (staging / "QUALITY.md").write_text(report, encoding="utf-8")
        publish_clean_data(staging, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=ROOT / "data" / "raw")
    parser.add_argument("--output-dir", type=Path, default=ROOT / "data" / "clean")
    parser.add_argument("--customers", type=Path, default=ROOT / "data" / "Bank Customer Churn Prediction.csv")
    parser.add_argument("--injection-log", type=Path, default=ROOT / "data" / "reference" / "injection_log.csv")
    args = parser.parse_args()
    if args.output_dir.resolve().is_relative_to(args.input_dir.resolve()):
        parser.error("The output directory must be separate from the raw input directory.")

    try:
        customers = pd.read_csv(args.customers, usecols=["customer_id"], **CSV_TEXT).customer_id
        if customers.empty or customers.eq("").any() or customers.duplicated().any():
            raise ValueError("The Kaggle input must contain unique, non-empty customer IDs.")
        transaction_bytes = (args.input_dir / TRANSACTIONS).read_bytes()
        transactions = pd.read_csv(BytesIO(transaction_bytes), **CSV_TEXT)
        behavior = pd.read_csv(args.input_dir / BEHAVIOR, **CSV_TEXT)
        clean = prepare_clean_data(transactions, behavior, customers)
        verify_login_gap(clean, args.injection_log)
        write_clean_data(args.output_dir, transaction_bytes, clean, quality_report(transactions, clean))
    except (ValueError, OSError) as error:
        parser.exit(1, f"Cleaning failed: {error}\n")
    print(f"Clean data: {len(clean):,} rows per table, {clean[FLAG].sum():,} app login gaps flagged.")


if __name__ == "__main__":
    main()
