from pathlib import Path
import runpy
from shutil import copy2
import subprocess
import sys

import pandas as pd
import pytest


ROOT = Path(__file__).resolve().parents[1]
GENERATOR = ROOT / "00_data_generation" / "generate_synthetic.py"
EDA = ROOT / "01_eda" / "analyze_raw_pilot.py"
CLEANER = ROOT / "02_data_cleaning" / "clean_data.py"
KAGGLE = ROOT / "data" / "Bank Customer Churn Prediction.csv"
TRANSACTIONS = "synthetic_transactions_monthly.csv"
BEHAVIOR = "synthetic_behavior_monthly.csv"
KEY = ["customer_id", "month"]


def run_script(script, *args, cwd=ROOT):
    result = subprocess.run(
        [sys.executable, str(script), *map(str, args)],
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode == 0, result.stderr


def test_default_generator_and_eda_share_data_raw(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    pd.read_csv(KAGGLE).head(300).to_csv(data / KAGGLE.name, index=False)
    for script in (GENERATOR, EDA):
        target = tmp_path / script.relative_to(ROOT)
        target.parent.mkdir()
        copy2(script, target)

    run_script(tmp_path / GENERATOR.relative_to(ROOT), cwd=tmp_path)
    assert (data / "raw" / TRANSACTIONS).is_file()
    assert (data / "raw" / BEHAVIOR).is_file()
    assert (data / "data_dictionary.md").is_file()
    assert (data / "reference" / "injection_log.csv").is_file()
    run_script(tmp_path / EDA.relative_to(ROOT), cwd=tmp_path)
    assert (tmp_path / "01_eda" / "pilot" / "EDA_RAW.md").is_file()


def test_kaggle_eda_groups_reconcile_to_the_original_labels(tmp_path):
    run_script(EDA.with_name("analyze_kaggle_profiles.py"), "--customers", KAGGLE, "--output-dir", tmp_path)
    source = pd.read_csv(KAGGLE)
    results = pd.read_csv(tmp_path / "churn_by_group.csv")
    totals = results.groupby("dimension")[["customers", "churn_cases"]].sum()
    assert (totals.customers == len(source)).all()
    assert (totals.churn_cases == source.churn.sum()).all()
    zero = results.loc[results.dimension.eq("balance") & results.group.eq("Zero balance")].iloc[0]
    assert zero.customers == source.balance.eq(0).sum()
    assert (tmp_path / "profile_distributions.png").is_file()
    assert (tmp_path / "profile_correlations.png").is_file()


@pytest.fixture(scope="module")
def pilot(tmp_path_factory):
    output = tmp_path_factory.mktemp("pilot")
    run_script(GENERATOR, "--output-dir", output)
    return output


def test_pilot_reconciles_counts_and_preserves_the_login_gap(pilot):
    raw_transactions = pd.read_csv(pilot / "raw" / TRANSACTIONS)
    duplicates = raw_transactions.loc[raw_transactions.duplicated()]
    assert len(raw_transactions) == 120_120
    assert len(duplicates) == 120
    assert duplicates.month.eq("2024-10").all() and duplicates.txn_count.gt(0).all()
    transactions = raw_transactions.drop_duplicates()
    behavior = pd.read_csv(pilot / "raw" / BEHAVIOR)
    assert len(transactions.drop_duplicates(KEY)) == len(transactions) == 120_000
    assert len(behavior.drop_duplicates(KEY)) == len(behavior) == 120_000
    joined = transactions.merge(behavior, on=KEY, validate="one_to_one")
    assert len(joined) == 120_000
    assert (joined.txn_count == joined[["app_txn", "atm_txn", "branch_txn"]].sum(axis=1)).all()
    assert (joined.app_attempts == joined.app_txn + joined.app_failures).all()
    starting_backlog = joined.sort_values(KEY).groupby("customer_id").tickets_open_eom.shift(fill_value=0)
    assert (starting_backlog + joined.tickets_opened - joined.tickets_closed == joined.tickets_open_eom).all()

    source = pd.read_csv(KAGGLE).set_index("customer_id")
    assert duplicates.merge(behavior, on=KEY, validate="one_to_one").app_incident_exposed.all()
    money = (transactions[["txn_amount", "monthly_inflow", "monthly_outflow", "ending_balance"]] * 100).round().astype(int)
    assert money.txn_amount.eq(money.monthly_inflow + money.monthly_outflow).all()
    opening = money.ending_balance.groupby(transactions.customer_id).shift()
    january = transactions.month.eq("2024-01")
    opening.loc[january] = (transactions.loc[january, "customer_id"].map(source.balance) * 100).round()
    assert money.ending_balance.eq(opening + money.monthly_inflow - money.monthly_outflow).all()
    assert money.loc[transactions.salary_received, "monthly_inflow"].gt(0).all()
    assert money.loc[transactions.txn_count.eq(0), "txn_amount"].eq(0).all()
    gap = joined.loc[joined.app_logins.isna()]
    assert len(gap) == 502
    assert gap.month.eq("2024-07").all()
    assert gap.customer_id.map(source.country).eq("Germany").all()
    assert gap.app_txn.gt(0).any()
    log = pd.read_csv(pilot / "reference" / "injection_log.csv")
    pd.testing.assert_frame_equal(gap[KEY].reset_index(drop=True), log.loc[log.defect.eq("missing_app_logins"), KEY].reset_index(drop=True))
    pd.testing.assert_frame_equal(duplicates[KEY].sort_values(KEY, ignore_index=True), log.loc[log.defect.eq("duplicate_transaction_row"), KEY].sort_values(KEY, ignore_index=True))


def test_same_seed_reproduces_raw_data_with_reordered_rows_and_flipped_churn(tmp_path):
    source = pd.read_csv(KAGGLE).head(300)
    original = tmp_path / "original.csv"
    changed = tmp_path / "changed.csv"
    source.to_csv(original, index=False)
    source.iloc[::-1].assign(churn=lambda df: 1 - df.churn).to_csv(changed, index=False)
    first = tmp_path / "first"
    second = tmp_path / "second"
    run_script(GENERATOR, "--input", original, "--output-dir", first)
    run_script(GENERATOR, "--input", changed, "--output-dir", second)
    for filename in (TRANSACTIONS, BEHAVIOR):
        assert (first / "raw" / filename).read_bytes() == (second / "raw" / filename).read_bytes()
    assert (first / "reference" / "injection_log.csv").read_bytes() == (
        second / "reference" / "injection_log.csv"
    ).read_bytes()


def test_failed_rerun_does_not_replace_any_previous_pilot_files(tmp_path):
    customers = tmp_path / "customers.csv"
    pd.read_csv(KAGGLE).head(300).to_csv(customers, index=False)
    output = tmp_path / "output"
    run_script(GENERATOR, "--input", customers, "--output-dir", output)
    blocked = output / "reference" / "injection_log.csv"
    blocked.rename(blocked.with_suffix(".saved"))
    blocked.mkdir()
    before = {path: path.read_bytes() for path in output.rglob("*") if path.is_file()}

    result = subprocess.run(
        [sys.executable, str(GENERATOR), "--input", str(customers), "--output-dir", str(output), "--seed", "43"],
        cwd=ROOT,
        capture_output=True,
    )
    assert result.returncode != 0
    assert {path: path.read_bytes() for path in output.rglob("*") if path.is_file()} == before


def test_eda_rejects_inconsistent_attempt_totals_with_matching_keys(pilot, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    pd.read_csv(pilot / "raw" / TRANSACTIONS).head(12).to_csv(raw / TRANSACTIONS, index=False)
    behavior = pd.read_csv(pilot / "raw" / BEHAVIOR, dtype={"app_logins": "Int64"}).head(12)
    behavior.loc[0, "app_attempts"] += 1
    behavior.to_csv(raw / BEHAVIOR, index=False)
    output = tmp_path / "report"

    result = subprocess.run(
        [sys.executable, str(EDA), "--input-dir", str(raw), "--output-dir", str(output)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode != 0
    assert "App attempts must reconcile with app successes and failures." in result.stderr
    assert not output.exists()


def test_eda_rejects_lexically_different_duplicates(pilot, tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    transactions = pd.read_csv(pilot / "raw" / TRANSACTIONS, dtype="string", keep_default_na=False).head(12)
    conflicting = transactions.iloc[[0]].assign(txn_amount=lambda row: row.txn_amount + "0")
    pd.concat([transactions, conflicting]).to_csv(raw / TRANSACTIONS, index=False)
    pd.read_csv(pilot / "raw" / BEHAVIOR).head(12).to_csv(raw / BEHAVIOR, index=False)
    output = tmp_path / "report"
    result = subprocess.run(
        [sys.executable, str(EDA), "--input-dir", str(raw), "--output-dir", str(output)],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode != 0
    assert "Merge keys are not unique" in result.stderr
    assert not output.exists()


def test_eda_reports_raw_channel_switch_and_recovery_without_editing_csv(tmp_path):
    raw = tmp_path / "raw"
    raw.mkdir()
    transactions = []
    behavior = []
    for customer_id in range(1, 6):
        exposed = customer_id != 5
        for period in pd.period_range("2024-01", "2024-12", freq="M"):
            app, other = (8, 2)
            if period.month == 9 and customer_id == 1:
                app, other = (4, 5)
            if customer_id in (2, 3, 4) and period.month >= 9:
                app, other = (4, 2)
                if (customer_id, period.month) in {(2, 10), (3, 11)}:
                    app, other = (7, 2)
            transactions.append({
                "customer_id": customer_id, "month": str(period), "app_txn": app,
                "atm_txn": other, "branch_txn": 0, "txn_count": app + other,
                "txn_amount": (app + other) * 100,
            })
            behavior.append({
                "customer_id": customer_id, "month": str(period),
                "app_incident_exposed": exposed, "app_attempts": app + 1, "app_failures": 1,
                "app_logins": None if (customer_id, period.month) == (2, 7) else 12,
                "tickets_open_eom": int(customer_id in (3, 4) and period.month == 9),
            })
    customers = tmp_path / "customers.csv"
    pd.DataFrame({
        "customer_id": range(1, 6), "country": ["France", "Germany", "Germany", "Spain", "France"],
    }).to_csv(customers, index=False)
    pd.DataFrame(transactions).to_csv(raw / TRANSACTIONS, index=False)
    pd.DataFrame(behavior).to_csv(raw / BEHAVIOR, index=False)
    before = {path: path.read_bytes() for path in raw.iterdir()}

    report = tmp_path / "report"
    run_script(EDA, "--input-dir", raw, "--customers", customers, "--output-dir", report)
    markdown = (report / "EDA_RAW.md").read_text(encoding="utf-8")
    assert "| Đổi kênh và giữ tổng giao dịch | 1/4 (25,0%) | 0/1 (0,0%) |" in markdown
    assert "| Tổng | 3 | 1 | 1 | 0 | 1 |" in markdown
    assert "| 2024-07 | Germany | 1 | 2 | 50,0% | 1 |" in markdown
    for filename in ("channels.png", "recovery.png", "login_coverage.png"):
        assert (report / filename).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")
        assert f"]({filename})" in markdown
    assert {path: path.read_bytes() for path in raw.iterdir()} == before


@pytest.fixture(scope="module")
def clean(pilot, tmp_path_factory):
    output = tmp_path_factory.mktemp("clean")
    raw = pilot / "raw"
    before = {name: (raw / name).read_bytes() for name in (TRANSACTIONS, BEHAVIOR)}
    run_script(
        CLEANER, "--input-dir", raw, "--output-dir", output,
        "--injection-log", pilot / "reference" / "injection_log.csv",
    )
    assert {name: (raw / name).read_bytes() for name in before} == before
    return output


def test_cleaning_preserves_values_and_flags_only_missing_logins(pilot, clean):
    raw = pilot / "raw"
    transactions = pd.read_csv(clean / TRANSACTIONS)
    pd.testing.assert_frame_equal(transactions, pd.read_csv(raw / TRANSACTIONS).drop_duplicates(ignore_index=True))
    assert len(transactions) == 120_000
    assert transactions.last_txn_date.isna().equals(transactions.txn_count.eq(0))

    behavior = pd.read_csv(clean / BEHAVIOR, dtype={"app_logins": "Int64"})
    original = pd.read_csv(raw / BEHAVIOR, dtype={"app_logins": "Int64"})
    flag = behavior.pop("app_logins_missing")
    pd.testing.assert_frame_equal(behavior, original)
    assert flag.equals(behavior.app_logins.isna())
    assert flag.sum() == 502
    assert behavior.app_logins.eq(0).sum() > 0
    assert "| Tuổi quan sát nhỏ nhất–lớn nhất | 18–92 | 18–92 |" in (clean / "QUALITY.md").read_text(encoding="utf-8")


@pytest.mark.parametrize(("column", "invalid", "rule"), [
    ("customer_id", "", "missing customer_id"),
    ("customer_id", "duplicate", "duplicate customer_id"),
    ("country", "Unknown", "invalid country"),
    ("gender", "", "invalid gender"),
    ("age", "17", "invalid age"),
    ("balance", "-0.01", "invalid balance"),
    ("balance", "inf", "invalid balance"),
])
def test_cleaner_checks_kaggle_profile_before_publishing(pilot, clean, tmp_path, column, invalid, rule):
    profiles = pd.read_csv(KAGGLE, dtype=str)
    duplicate = invalid == "duplicate"
    profiles.loc[0, column] = profiles.loc[1, column] if duplicate else invalid
    customer_csv = tmp_path / KAGGLE.name
    profiles.to_csv(customer_csv, index=False)
    before = {name: (clean / name).read_bytes() for name in (TRANSACTIONS, BEHAVIOR, "QUALITY.md")}

    result = subprocess.run(
        [sys.executable, str(CLEANER), "--input-dir", str(pilot / "raw"), "--output-dir", str(clean),
         "--customers", str(customer_csv), "--injection-log", str(pilot / "reference" / "injection_log.csv")],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
    )
    assert result.returncode != 0
    assert f"{rule}: {2 if duplicate else 1}" in result.stderr
    assert {name: (clean / name).read_bytes() for name in before} == before


@pytest.mark.parametrize(("defect", "error"), [
    ("duplicate", "Duplicate customer-month key"),
    ("wrong_total", "Transaction counts must equal the sum across channels"),
    ("wrong_balance", "Closing balances must reconcile"),
    ("wrong_login_gap", "Login gap does not match the injection log"),
])
def test_cleaner_does_not_publish_invalid_inputs(pilot, tmp_path, defect, error):
    raw = tmp_path / "raw"
    raw.mkdir()
    tx = pd.read_csv(pilot / "raw" / TRANSACTIONS)
    behavior = pd.read_csv(pilot / "raw" / BEHAVIOR, dtype={"app_logins": "Int64"})
    if defect == "duplicate":
        conflicting = tx.iloc[[0]].assign(txn_amount=lambda row: row.txn_amount + 1)
        tx = pd.concat([tx, conflicting], ignore_index=True)
    elif defect == "wrong_total":
        tx.loc[0, "txn_count"] += 1
    elif defect == "wrong_balance":
        tx.loc[0, "ending_balance"] = round(tx.loc[0, "ending_balance"] + 0.01, 2)
    else:
        behavior.loc[0, "app_logins"] = pd.NA
    tx.to_csv(raw / TRANSACTIONS, index=False)
    behavior.to_csv(raw / BEHAVIOR, index=False)
    output = tmp_path / "clean"

    result = subprocess.run(
        [sys.executable, str(CLEANER), "--input-dir", str(raw), "--output-dir", str(output),
         "--injection-log", str(pilot / "reference" / "injection_log.csv")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode != 0
    assert error in result.stderr
    assert "15565701" in result.stderr
    assert not output.exists()


def test_eda_comparison_reports_channel_switch_recovery_and_coverage(pilot, clean, tmp_path):
    run_script(EDA, "--input-dir", pilot / "raw", "--compare-with", clean, "--output-dir", tmp_path)
    markdown = (tmp_path / "EDA_BEFORE_AFTER.md").read_text(encoding="utf-8")
    for label in ("Đổi kênh, nhóm chịu sự cố", "Chưa đạt ngưỡng phục hồi đến hết tháng 12"):
        row = next(line.split("|") for line in markdown.splitlines() if line.startswith(f"| {label} |"))
        assert row[2] == row[3]
    assert "| Lượt đăng nhập thiếu | 502 | 502 |" in markdown
    assert "| Cờ đăng nhập thiếu | 0 | 502 |" in markdown
    assert "| Số dòng giao dịch | 120.120 | 120.000 |" in markdown
    assert "| Dòng giao dịch sao chép hoàn toàn | 120 | 0 |" in markdown
    assert all((tmp_path / name).is_file() for name in ("channels.png", "recovery.png", "login_coverage.png", "silent_churn.png"))


def test_silent_churn_uses_inclusive_thresholds_and_consecutive_observed_months():
    summarize = runpy.run_path(str(EDA))["summarize_silent_churn"]
    records = []
    for customer, followup in {
        1: [(9, 60), (9, 60), (12, 100)],
        2: [(9, 60), (None, 50), (9, 60)],
        3: [(9, 60), (9, 61), (9, 60)],
        4: [(9, 0.05), (9, 0.05), (12, 0.23)],
    }.items():
        baseline = [(10, 0.01), (None, 0.01), (10, 0.23)] if customer == 4 else [(10, 100), (None, 100), (10, 100)]
        for month, values in zip([6, 7, 8, 10, 11, 12], [*baseline, *followup]):
            records.append({"customer_id": customer, "month": f"2024-{month:02d}",
                            "app_logins": values[0], "monthly_inflow": values[1],
                            "app_incident_exposed": True, "salary_received": month < 9})
    labels, _ = summarize(pd.DataFrame(records))
    assert labels.silent_churn.to_dict() == {1: True, 2: False, 3: False, 4: True}


def test_cleaner_does_not_publish_when_output_is_in_use(pilot, tmp_path):
    output = tmp_path / "clean"
    active_publish = tmp_path / ".clean.publishing"
    active_publish.mkdir()

    result = subprocess.run(
        [sys.executable, str(CLEANER), "--input-dir", str(pilot / "raw"), "--output-dir", str(output),
         "--injection-log", str(pilot / "reference" / "injection_log.csv")],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert result.returncode != 0
    assert "Another publish is using" in result.stderr
    assert active_publish.is_dir()
    assert not output.exists()
