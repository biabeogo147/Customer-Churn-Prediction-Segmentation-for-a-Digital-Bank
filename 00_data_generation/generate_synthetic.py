"""Generate the monthly app-incident and Silent Churn pilot from Kaggle profiles."""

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
INPUT_COLUMNS = ["customer_id", "country", "age", "active_member", "products_number", "estimated_salary", "balance"]
CHANNELS = ["atm_txn", "app_txn", "branch_txn"]


def monthly_cash_flows(completed, opening, salary_active, funding_changed, salary_cents, avg_ticket, rng):
    salary_received = salary_active & (completed > 0)
    ordinary_count = completed - salary_received
    incoming_count = rng.binomial(ordinary_count, np.where(funding_changed, 0.14, 0.28))
    outgoing_count = ordinary_count - incoming_count
    in_ticket = np.maximum(1, np.rint(100 * avg_ticket * rng.lognormal(0.10, 0.25, len(completed))).astype(int))
    out_ticket = np.maximum(1, np.rint(100 * avg_ticket * rng.lognormal(0, 0.25, len(completed))).astype(int))
    incoming = incoming_count * in_ticket + salary_received * salary_cents
    # Where there are not enough funds for even one cent per debit, one movement is a top-up.
    top_up = opening + incoming < outgoing_count
    incoming += top_up * np.maximum(in_ticket, outgoing_count)
    outgoing_count -= top_up
    outgoing = np.minimum(outgoing_count * out_ticket, opening + incoming)
    return incoming, outgoing, opening + incoming - outgoing, salary_received


def simulate(customers, rng, cash_rng):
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
    flexibility = rng.beta(2, 2, size)
    incident_impact = np.zeros(size)
    activity_loss = np.zeros(size)
    switch_pressure = np.zeros(size)
    backlog = np.zeros(size, dtype=int)
    balance = np.rint(customers.balance.to_numpy() * 100).astype(np.int64)
    salary_cents = np.rint((1_200 + 0.012 * salary) * cash_rng.lognormal(0, 0.20, size) * 100).astype(np.int64)
    salary_active = cash_rng.random(size) < np.where(active == 1, 0.65, 0.40)
    funding_changed = np.zeros(size, dtype=bool)
    transaction_months = []
    behavior_months = []

    for index, period in enumerate(MONTHS):
        had_backlog = backlog > 0
        if period > INCIDENT:
            funding_probability = 0.015 + 0.32 * incident_impact * (1 - flexibility) + 0.06 * (exposed & had_backlog)
            left_salary = salary_active & (cash_rng.random(size) < funding_probability)
            salary_active &= ~left_salary
            funding_changed |= left_salary

        demand = rng.poisson(monthly_demand * (1 - activity_loss) * seasonal[index] * rng.lognormal(0, 0.10, size))
        planned_app = rng.binomial(demand, app_probability)
        diverted = rng.binomial(planned_app, switch_pressure)
        app_attempts = planned_app - diverted
        planned_other = demand - app_attempts
        incident_now = exposed & (period == INCIDENT)

        app_failures = rng.binomial(app_attempts, np.where(incident_now, 0.45, 0.03))
        rerouted = rng.binomial(app_failures, np.where(incident_now, 0.15 + 0.75 * flexibility, 0.15))
        app_success = app_attempts - app_failures
        other_success = planned_other + rerouted
        atm_success = rng.binomial(other_success, atm_probability)
        completed = app_success + other_success
        incoming, outgoing, balance, salary_received = monthly_cash_flows(
            completed, balance, salary_active, funding_changed, salary_cents, avg_ticket, cash_rng,
        )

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
        if period == INCIDENT:
            incident_impact = exposed * app_failures / np.maximum(1, app_attempts)
            activity_loss = 0.8 * incident_impact * (1 - flexibility)
            switch_pressure = 0.6 * incident_impact * flexibility
        elif period > INCIDENT:
            activity_loss *= np.where(backlog > 0, 0.82, 0.60)
            switch_pressure *= 0.6

        keys = {"customer_id": ids, "month": str(period)}
        transaction_months.append(pd.DataFrame({
            **keys, "txn_count": completed, "txn_amount": (incoming + outgoing) / 100, "atm_txn": atm_success,
            "app_txn": app_success, "branch_txn": other_success - atm_success,
            "last_txn_date": last_date, "monthly_inflow": incoming / 100,
            "monthly_outflow": outgoing / 100, "ending_balance": balance / 100, "salary_received": salary_received,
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
    log = log.assign(column="app_logins", defect="missing_app_logins", table="behavior")
    behavior["app_logins"] = behavior.app_logins.astype("Int64")
    behavior.loc[missing, "app_logins"] = pd.NA
    return log.reset_index(drop=True)


def inject_transaction_replay(transactions, behavior, rng):
    eligible = transactions.index[
        transactions.month.eq("2024-10") & behavior.app_incident_exposed & transactions.txn_count.gt(0)
    ]
    selected = np.sort(rng.choice(eligible, size=min(120, len(eligible)), replace=False))
    copies = transactions.loc[selected]
    log = copies[KEY].assign(original_value=pd.NA, column="*", defect="duplicate_transaction_row", table="transactions")
    return pd.concat([transactions, copies], ignore_index=True), log


def validate_pilot(transactions, behavior, customers):
    expected_rows = len(customers) * len(MONTHS)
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
    money = transactions[["txn_amount", "monthly_inflow", "monthly_outflow", "ending_balance"]].mul(100).round().astype("int64")
    january = transactions.month.eq("2024-01")
    opening = money.ending_balance.groupby(transactions.customer_id).shift(fill_value=0)
    opening.loc[january] = transactions.loc[january, "customer_id"].map(customers.set_index("customer_id").balance).mul(100).round().astype("int64")
    if not money.txn_amount.eq(money.monthly_inflow + money.monthly_outflow).all():
        raise ValueError("Gross amounts must reconcile with inflow and outflow.")
    if not money.ending_balance.eq(opening + money.monthly_inflow - money.monthly_outflow).all():
        raise ValueError("Closing balances must reconcile between months.")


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

Bản Silent Churn dùng seed {seed} và hồ sơ của {customers} khách hàng Kaggle. Kỳ quan sát từ 2024-01 đến 2024-12.
Mỗi cặp customer_id và month có một quan sát gốc trong mỗi bảng. Bản giao dịch thô có thêm các dòng sao chép để kiểm tra cleaning.

## Dữ liệu giao dịch

Tệp [synthetic_transactions_monthly.csv](raw/synthetic_transactions_monthly.csv).

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| customer_id | số nguyên | mã khách | Có trong Kaggle | Giữ nguyên khóa Kaggle. |
| month | văn bản | tháng | 2024-01 đến 2024-12 | Tháng quan sát, định dạng YYYY-MM. |
| txn_count | số nguyên | lượt | ≥ 0 | Tổng giao dịch thành công qua ba kênh. Nhu cầu nền phụ thuộc mức hoạt động, số sản phẩm, độ tuổi, dao động cá nhân và mùa vụ. Một phần khách có mức sử dụng thấp ổn định. |
| txn_amount | số thập phân | EUR | ≥ 0, bằng 0 nếu txn_count = 0 | Tổng dòng tiền vào và ra của các giao dịch thành công. |
| atm_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch ATM thành công. Tỷ trọng ATM trong giao dịch ngoài app phụ thuộc tuổi và dao động giữa khách. |
| app_txn | số nguyên | lượt | 0 đến txn_count | Số lượt thử trên app trừ số lượt thất bại. |
| branch_txn | số nguyên | lượt | 0 đến txn_count | Giao dịch thành công ngoài app sau khi trừ phần qua ATM. |
| last_txn_date | ngày | ngày | Nằm trong month, để trống nếu txn_count = 0 | Lấy mẫu ngày cuối dựa trên số giao dịch thành công và số ngày trong tháng. |
| monthly_inflow | số thập phân | EUR | ≥ 0 | Tổng tiền vào từ giao dịch thành công, gồm khoản nhận lương nếu có. |
| monthly_outflow | số thập phân | EUR | 0 đến số dư đầu tháng cộng tiền vào | Tổng tiền ra từ giao dịch thành công trong giới hạn tiền khả dụng. |
| ending_balance | số thập phân | EUR | ≥ 0 | Số dư đầu tháng cộng tiền vào, trừ tiền ra. Dùng số dư Kaggle làm giá trị khởi tạo giả lập cho tháng 1. |
| salary_received | boolean | cờ | True hoặc False | Một giao dịch tiền vào thành công được dành cho khoản lương nếu khách còn lịch nhận lương và có giao dịch trong tháng. |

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

- Khả năng đổi kênh được lấy mẫu từ Beta(2, 2). Trong tháng 9, xác suất thử lại ngoài app của khách gặp sự cố là 15% cộng 75% nhân với khả năng đổi kênh.
  Trong tháng 10, mức giảm nhu cầu ban đầu bằng 80% tỷ lệ lỗi tháng 9 nhân với phần ít linh hoạt. Mức này giữ lại 82% sau tháng còn tồn hỗ trợ và 60% sau tháng hết tồn.
  Tỷ lệ chuyển lượt app sang kênh khác ban đầu bằng 60% tỷ lệ lỗi nhân với khả năng đổi kênh, rồi giữ lại 60% qua mỗi tháng.
- Lịch nhận lương ban đầu được lấy mẫu với xác suất 65% ở khách hoạt động và 40% ở nhóm còn lại. Thu nhập Kaggle làm tham số cho quy mô khoản lương giả lập, với mức trung vị điều kiện bằng 1.200 EUR cộng 1,2% giá trị thu nhập.
  Từ tháng 10, xác suất rời lịch nhận lương mỗi tháng bắt đầu từ 1,5%, tăng theo tỷ lệ lỗi tháng 9 và còn yêu cầu hỗ trợ ở nhóm chịu sự cố. Khách rời lịch giữ trạng thái đến hết năm. Tỷ trọng giao dịch vào thông thường lần lượt là 28% với khách còn duy trì quan hệ ban đầu và 14% sau khi rời lịch.
- Mô hình mô phỏng tài khoản không thấu chi. Nếu thiếu tiền cho các giao dịch ra, một giao dịch được phân bổ thành khoản nạp thông thường. Toàn bộ phép cân đối tiền chạy theo cent.
- Nhu cầu và hành vi được sinh từ hồ sơ khách và kịch bản. Nhãn Kaggle dành cho phân tích sau khi sinh dữ liệu.
- [Nhật ký lỗi ghi nhận](reference/injection_log.csv) lưu khóa, bảng và loại lỗi. Lỗi đăng nhập lưu thêm giá trị trước khi làm trống. Lỗi đồng bộ sao chép tối đa 120 dòng có giao dịch của nhóm chịu sự cố tháng 10.

## Các trường bổ sung trong bảng sạch và mô phỏng 2025

| Cột | Kiểu | Đơn vị | Giá trị hợp lệ | Cách sinh hoặc giả định |
|---|---|---|---|---|
| app_logins_missing | boolean | cờ | True hoặc False | Trong bảng hành vi sạch và tiếp nối, bằng True đúng khi app_logins bị thiếu. Lượt đăng nhập quan sát bằng 0 có cờ False. |
| churn_next_quarter_simulated | số nguyên | cờ | 0 hoặc 1 | Bằng 1 khi sự kiện được lấy mẫu trong quý và 0 với khách đủ điều kiện không có sự kiện. |
| event_month | văn bản có thể trống | tháng | 2025-01 đến 2025-03 cho Q1 và 2025-04 đến 2025-06 cho Q2 | Tháng đầu tiên có sự kiện mô phỏng. Với khách đủ điều kiện, ô trống tương ứng với nhãn 0. |
| customer_id trong bảng nhãn | số nguyên | mã khách | Có trong Kaggle và thuộc tập đủ điều kiện của quý | Mỗi khách xuất hiện tối đa một lần trong bảng nhãn của mỗi quý và mỗi kịch bản. |

- Q1 mô phỏng cho các khách trong bảng đặc trưng tại 31/12/2024. Q2 xét khách chưa có sự kiện trong Q1. Khách có sự kiện Q1 không có dòng nhãn Q2.
- Xác suất sự kiện tháng là sigmoid của tổng gồm hệ số chặn −3,6, mức giảm dòng tiền vào, 0,75 lần mức giảm giao dịch, 0,5 lần số yêu cầu còn mở chia 3 và hai nhiễu chuẩn có độ lệch chuẩn 0,75 theo khách và 0,4 theo tháng. Hai mức giảm và tồn đã chuẩn hóa được chặn trong [0, 1]. Mức giảm bằng 0 nếu không có kỳ nền dương. Q1 dùng tín hiệu đã biết khi chốt cuối năm. Q2 dùng hai cửa sổ ba tháng đã kết thúc trước tháng sự kiện và tồn của tháng liền trước.
- Các dòng 2025 gồm tháng sự kiện và dừng sau tháng đó. Telemetry chọn không hoàn lại 20% (làm tròn) tập đủ điều kiện Q2 rồi làm trống log của các tháng 4–5 còn quan sát được. Kịch bản tài chính chọn 15% (làm tròn) trong số khách đủ điều kiện Q2 có ít nhất hai khoản lương ghi nhận ở Q1 rồi ngừng lịch nhận lương từ tháng 4.

### Quy tắc riêng cho hai bảng tiếp nối 2025

Hai bảng giữ kiểu và đơn vị như giai đoạn 2024. Các quy tắc sau xác định miền thời gian và cơ chế sinh cho năm 2025.

| Trường | Miền hoặc cách sinh trong giai đoạn tiếp nối |
|---|---|
| customer_id, month | Mã khách Kaggle. Tháng từ 2025-01 đến 2025-06, giới hạn đến tháng sự kiện nếu có. |
| txn_count | Tổng giao dịch thành công theo kênh. Nhu cầu Poisson lấy mức bình quân Q4/2024 sau khi loại mùa vụ, rồi áp lại mùa vụ và nhiễu lognormal độ lệch chuẩn log 0,10. |
| app_attempts, app_failures, app_txn | Lượt thử lấy mẫu từ nhu cầu với xác suất app dựa trên Q4/2024, làm trơn bằng 5 lượt theo thiên hướng app của tuổi. Xác suất lỗi mỗi lượt là 3%. App thành công bằng lượt thử trừ lượt lỗi. |
| atm_txn, branch_txn | Giao dịch ngoài app gồm lượt dự kiến ngoài app và 15% lượt lỗi được lấy mẫu thử lại. Xác suất ATM làm trơn từ số lượt ngoài app ở Q4/2024, cộng 1,5 lượt ATM trên 5 lượt giả định. Phần còn lại qua chi nhánh. |
| txn_amount, monthly_inflow, monthly_outflow, ending_balance | Giá trị giao dịch gộp bằng tiền vào cộng tiền ra. Luồng tiền dùng cùng cơ chế không thấu chi, với số dư mở tháng 1 lấy từ cuối tháng 12 và quy mô giao dịch thường ước tính từ lịch sử sau khi trừ phần lương. Số dư cuối tháng nối sang đầu tháng sau. |
| salary_received | Khởi tạo lịch nhận lương cho khách có ít nhất hai lần nhận lương trong 2024 và còn nhận ở tháng hoạt động gần nhất. Ước tính khoản lương bằng số tiền vào nhỏ nhất trong các tháng từng nhận lương. Một lượt tiền vào dành cho lương nếu lịch còn hoạt động và tháng có giao dịch. |
| last_txn_date | Ngày cuối được lấy mẫu từ số ngày trong tháng và số giao dịch thành công. Trống hợp lệ khi không có giao dịch. |
| app_incident_exposed | Giữ nguyên cờ nhóm chịu sự cố tháng 9/2024. |
| app_logins, app_logins_missing | Lượt login lấy mẫu Poisson với kỳ vọng 0,2 + 2 lần xác suất app + 1,5 lần lượt thử. Cờ thiếu chỉ bật khi dữ liệu bị che trong kịch bản telemetry. |
| tickets_opened, tickets_closed, tickets_open_eom | Mở mới gồm mẫu nhị thức từ số lỗi với xác suất 25% và nhiễu Poisson 0,07. Xử lý với xác suất 78% trên số yêu cầu khả dụng. Tồn đầu tháng 1 lấy từ tháng 12, sau đó cộng mở mới và trừ đã xử lý. |

## KPI nghiệp vụ

| Chỉ số | Công thức và đơn vị | Kỳ đo và đối tượng |
|---|---|---|
| Churn Kaggle | Số hồ sơ có nhãn churn bằng 1 chia tổng hồ sơ trong nhóm, % | Dữ liệu gốc có một dòng mỗi khách. Nhãn không kèm ngày hoặc quý. |
| Churn mô phỏng Q1 | Số khách có sự kiện tháng 1–3 chia số khách có nhãn Q1 trong tập đang báo cáo, % | Q1/2025. Ghi riêng mẫu số toàn bộ hồ sơ và tập kiểm thử khi so sánh. |
| Churn mô phỏng Q2 | Số khách có sự kiện tháng 4–6 chia số khách có nhãn Q2 trong tập và kịch bản đang báo cáo, % | Q2/2025. Tập kiểm thử forward gồm những khách kiểm thử Q1 còn đủ điều kiện tại 31/03. |
| Silent Churn | Số khách có login ≥90% và tiền vào ≤60% mức bình quân nền trong cùng hai tháng liên tiếp, chia số khách đủ điều kiện trong nhóm, % | Kỳ nền tháng 6–8 có ít nhất hai số login quan sát, login bình quân dương và ít nhất hai tháng có tiền vào dương. Kiểm tra các cặp tháng 10–11 hoặc 11–12. Một tháng thiếu login không đạt điều kiện. |
| CLV | Tổng đóng góp ròng kỳ vọng trong tương lai của một khách, chiết khấu về hiện tại, EUR/khách | Để ước tính cần đóng góp ròng theo kỳ, xác suất duy trì, thời hạn và tỷ lệ chiết khấu. |
| Chi phí liên hệ | Số lượt thực hiện nhân 6 EUR/lượt, tối đa 900 EUR nếu dùng đủ 150 lượt trong kịch bản cơ sở | Một chiến dịch của quý mô phỏng. |
| Đóng góp giữ chân một quý | 12 EUR + biên quý nhân số dư cuối tháng bình quân trong ba tháng gần nhất, EUR/khách giữ được | Giả định của Campaign Planner để tính giá trị giữ chân kỳ vọng trong một quý. |

Với dữ liệu tham chiếu seed 42, nhãn Kaggle có 2.037/10.000 ca. Q1 mô phỏng có 1.286/10.000 ca toàn bộ và 193/1.500 ca trong tập kiểm thử. Q2 có 170/1.307 ca trong hai kịch bản bình thường và telemetry, 174/1.307 trong kịch bản tài chính. Silent Churn có 319/5.238 khách đủ điều kiện trong nhóm chịu sự cố và 112/4.261 khách đủ điều kiện trong nhóm đối chiếu.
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
    rng, cash_rng, login_rng, replay_rng = map(np.random.default_rng, np.random.SeedSequence(args.seed).spawn(4))
    transactions, behavior = simulate(customers, rng, cash_rng)
    validate_pilot(transactions, behavior, customers)
    login_log = inject_telemetry_gap(behavior, customers, login_rng)
    transactions, replay_log = inject_transaction_replay(transactions, behavior, replay_rng)
    injection_log = pd.concat([login_log, replay_log], ignore_index=True)
    write_pilot(args.output_dir, transactions, behavior, injection_log, args.seed)
    print(f"Pilot seed {args.seed}: {len(transactions):,} raw transactions ({len(replay_log)} replays), "
          f"{len(behavior):,} behavior rows ({len(login_log)} login gaps).")


if __name__ == "__main__":
    main()
