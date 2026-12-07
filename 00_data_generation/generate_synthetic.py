"""Module 1 - sinh du lieu tong hop (hanh vi + giao dich) cho Kaggle 'Bank Customer Churn Prediction'.

Chay:  python generate_synthetic.py
Dau ra (tinh theo thu muc Ex8):
  data/raw/synthetic_transactions_monthly.csv
  data/raw/synthetic_behavior.csv
  00_data_generation/injection_log.csv        (dap an: cac loi da cai co kiem soat)
  00_data_generation/data_dictionary.xlsx / data_dictionary.md

Gia dinh thoi gian: snapshot = 2024-12-31. Hanh vi quan sat 12 thang 2024-01..2024-12.
Nhan churn (Kaggle) duoc hieu la khach roi di sau snapshot; hanh vi chi dung thong tin truoc snapshot.
"""
from pathlib import Path

import numpy as np
import pandas as pd
from faker import Faker

SEED = 42
ROOT = Path(__file__).resolve().parents[1]
KAGGLE = ROOT / "Bank Customer Churn Prediction.csv"
RAW = ROOT / "data" / "raw"
GEN = ROOT / "00_data_generation"
RAW.mkdir(parents=True, exist_ok=True)

SNAPSHOT = pd.Timestamp("2024-12-31")
MONTHS = pd.period_range("2024-01", "2024-12", freq="M")
CHANNEL_LABEL = {"atm": "ATM", "app": "Mobile App", "branch": "Branch"}

rng = np.random.default_rng(SEED)
fake = Faker()
Faker.seed(SEED)

k = pd.read_csv(KAGGLE)
n = len(k)
churn = k["churn"].to_numpy()
active = k["active_member"].to_numpy()
age = k["age"].to_numpy()
prods = k["products_number"].to_numpy()
sal = k["estimated_salary"].to_numpy()
germany = (k["country"] == "Germany").to_numpy()

# ------------------------------------------------------------------ giao dich theo thang
# so giao dich co so / thang: phu thuoc active, so san pham, tuoi (tre dung nhieu hon)
lam = 5 + 6 * active + 1.2 * prods + np.clip(45 - age, 0, 25) * 0.15
lam = lam * rng.lognormal(0, 0.25, n)

# churner: ~80% co xu huong giam dan o 6 thang cuoi (con lai khong thay doi -> nhieu thuc te)
declines = (churn == 1) & (rng.random(n) < 0.8)
floor = rng.uniform(0.25, 0.6, n)  # muc con lai o thang 12
ramp = np.clip((np.arange(12) - 5) / 6, 0, 1)  # 0 cho thang 1-6, tang tuyen tinh den 1 o thang 12
mult = np.ones((n, 12))
mult[declines] = 1 - np.outer(1 - floor[declines], ramp)
mult *= rng.normal(1, 0.06, (n, 12))  # nhieu thang
seasonal = 1 + 0.12 * np.cos((np.arange(12) - 11) / 12 * 2 * np.pi)  # mua vu nhe, dinh o thang 12

txn_count = rng.poisson(np.clip(lam[:, None] * mult * seasonal, 0.05, None))

# cau truc kenh: tre -> app nhieu; lon tuoi -> chi nhanh/ATM nhieu
app_w = np.clip(0.75 - (age - 18) * 0.009, 0.1, 0.8)
atm_w = 0.12 + (age - 18) * 0.003
br_w = np.clip(1 - app_w - atm_w, 0.03, None)
w = np.stack([atm_w, app_w, br_w], axis=1)
w = w * rng.lognormal(0, 0.3, w.shape)
w /= w.sum(axis=1, keepdims=True)

atm = np.zeros((n, 12), int)
app = np.zeros((n, 12), int)
br = np.zeros((n, 12), int)
for m in range(12):
    for i_chunk in range(0, n, 2000):
        sl = slice(i_chunk, i_chunk + 2000)
        draws = np.array([rng.multinomial(c, p) for c, p in zip(txn_count[sl, m], w[sl])])
        atm[sl, m], app[sl, m], br[sl, m] = draws[:, 0], draws[:, 1], draws[:, 2]

ticket = (40 + (sal / 1000) * 0.5) * rng.lognormal(0, 0.35, n)  # gia tri TB moi giao dich (EUR)
txn_amount = np.round(txn_count * ticket[:, None] * rng.lognormal(0, 0.15, (n, 12)), 2)

tx = pd.DataFrame(
    {
        "customer_id": np.repeat(k["customer_id"].to_numpy(), 12),
        "month": np.tile([str(p) for p in MONTHS], n),
        "txn_count": txn_count.ravel(),
        "txn_amount": txn_amount.ravel(),
        "atm_txn": atm.ravel(),
        "app_txn": app.ravel(),
        "branch_txn": br.ravel(),
    }
)

# ------------------------------------------------------------------ hanh vi theo khach
logins = rng.poisson(np.clip((4 + 12 * active + np.clip(45 - age, 0, 25) * 0.4) * np.where(churn == 1, 0.55, 1.0), 0.1, None))
complaints = rng.poisson(0.35 + 0.6 * churn + 0.25 * germany)
svc_calls = complaints + rng.poisson(0.8 + 0.4 * (prods >= 3))

last_idx = np.array([(np.nonzero(r)[0].max() if r.any() else -1) for r in txn_count])
last_date = []
for i in range(n):
    if last_idx[i] < 0:
        last_date.append(pd.Timestamp("2023-12-15"))
    else:
        p = MONTHS[last_idx[i]]
        last_date.append(pd.Timestamp(fake.date_between(p.start_time.date(), p.end_time.date())))

tot_ch = np.stack([atm.sum(1), app.sum(1), br.sum(1)], axis=1)
pref = np.array(["ATM", "Mobile App", "Branch"])[tot_ch.argmax(1)]

bh = pd.DataFrame(
    {
        "customer_id": k["customer_id"],
        "app_logins_30d": logins,
        "complaints_12m": complaints,
        "customer_service_calls_12m": svc_calls,
        "last_txn_date": pd.Series(last_date).dt.strftime("%Y-%m-%d"),
        "preferred_channel": pref,
    }
)

clean_tx, clean_bh = tx.copy(), bh.copy()

# ------------------------------------------------------------------ cai loi co kiem soat
log = []


def L(table, defect, col, idx_or_none, cid, month, orig, new):
    log.append(dict(table=table, defect_type=defect, column=col, customer_id=cid, month=month,
                    original_value=orig, injected_value=new))


def pick(df, frac):
    return rng.choice(df.index.to_numpy(), size=int(len(df) * frac), replace=False)


# --- behavior ---
for i in pick(bh, 0.04):
    L("behavior", "missing", "app_logins_30d", i, bh.at[i, "customer_id"], "", bh.at[i, "app_logins_30d"], "")
    bh.at[i, "app_logins_30d"] = np.nan
for i in pick(bh, 0.03):
    L("behavior", "missing", "preferred_channel", i, bh.at[i, "customer_id"], "", bh.at[i, "preferred_channel"], "")
    bh.at[i, "preferred_channel"] = np.nan
variants = {"ATM": ["atm", "Atm", "ATM "], "Mobile App": ["mobile app", "Mobile_App", "app", "APP"], "Branch": ["branch", "BRANCH", "Branch "]}
bh["preferred_channel"] = bh["preferred_channel"].astype(object)
for i in pick(bh, 0.06):
    v = bh.at[i, "preferred_channel"]
    if isinstance(v, str):
        nv = str(rng.choice(variants[v]))
        L("behavior", "inconsistent_label", "preferred_channel", i, bh.at[i, "customer_id"], "", v, nv)
        bh.at[i, "preferred_channel"] = nv
for i in pick(bh, 0.005):
    L("behavior", "outlier_invalid", "app_logins_30d", i, bh.at[i, "customer_id"], "", bh.at[i, "app_logins_30d"], 999)
    bh.at[i, "app_logins_30d"] = 999
for i in pick(bh, 0.003):
    L("behavior", "negative_value", "complaints_12m", i, bh.at[i, "customer_id"], "", bh.at[i, "complaints_12m"], -1)
    bh.at[i, "complaints_12m"] = -1
for i in pick(bh, 0.005):
    nv = (SNAPSHOT + pd.Timedelta(days=int(rng.integers(5, 400)))).strftime("%Y-%m-%d")
    L("behavior", "future_date", "last_txn_date", i, bh.at[i, "customer_id"], "", bh.at[i, "last_txn_date"], nv)
    bh.at[i, "last_txn_date"] = nv
# khach thieu han trong bang hanh vi (toan ven tham chieu)
drop_ids = rng.choice(bh.index.to_numpy(), size=int(n * 0.01), replace=False)
for i in drop_ids:
    L("behavior", "missing_row", "customer_id", i, bh.at[i, "customer_id"], "", "present", "absent")
bh = bh.drop(index=drop_ids)
# dong trung
dup_idx = rng.choice(bh.index.to_numpy(), size=int(n * 0.01), replace=False)
for i in dup_idx:
    L("behavior", "duplicate_row", "*", i, bh.at[i, "customer_id"], "", "1 row", "2 rows")
bh = pd.concat([bh, bh.loc[dup_idx]], ignore_index=True)

# --- transactions ---
for i in pick(tx, 0.03):
    L("transactions", "missing", "txn_amount", i, tx.at[i, "customer_id"], tx.at[i, "month"], tx.at[i, "txn_amount"], "")
    tx.at[i, "txn_amount"] = np.nan
for i in pick(tx, 0.003):
    v = tx.at[i, "txn_amount"]
    if pd.notna(v) and v > 0:
        L("transactions", "negative_value", "txn_amount", i, tx.at[i, "customer_id"], tx.at[i, "month"], v, -v)
        tx.at[i, "txn_amount"] = -v
for i in pick(tx, 0.01):
    old = tx.at[i, "txn_count"]
    L("transactions", "inconsistent_sum", "txn_count", i, tx.at[i, "customer_id"], tx.at[i, "month"], old, old + 3)
    tx.at[i, "txn_count"] = old + 3  # txn_count != atm+app+branch
miss_rows = rng.choice(tx.index.to_numpy(), size=int(len(tx) * 0.004), replace=False)
for i in miss_rows:
    L("transactions", "missing_row", "month", i, tx.at[i, "customer_id"], tx.at[i, "month"], "present", "absent")
tx = tx.drop(index=miss_rows)
dup_tx = rng.choice(tx.index.to_numpy(), size=int(len(tx) * 0.005), replace=False)
for i in dup_tx:
    L("transactions", "duplicate_row", "*", i, tx.at[i, "customer_id"], tx.at[i, "month"], "1 row", "2 rows")
tx = pd.concat([tx, tx.loc[dup_tx]], ignore_index=True)
tx = tx.sample(frac=1, random_state=SEED).reset_index(drop=True)  # tron thu tu nhu du lieu that

tx.to_csv(RAW / "synthetic_transactions_monthly.csv", index=False)
bh.to_csv(RAW / "synthetic_behavior.csv", index=False)
pd.DataFrame(log).to_csv(GEN / "injection_log.csv", index=False)
clean_tx.to_csv(GEN / "_ground_truth_transactions_clean.csv", index=False)
clean_bh.to_csv(GEN / "_ground_truth_behavior_clean.csv", index=False)

# ------------------------------------------------------------------ data dictionary
SYN = [
    # (table, column, type, unit, valid range, generation logic / business assumption)
    ("synthetic_transactions_monthly", "customer_id", "int", "-", "must exist in Kaggle customer_id", "Join key to the Kaggle table."),
    ("synthetic_transactions_monthly", "month", "string (YYYY-MM)", "month", "2024-01 .. 2024-12", "12 months before snapshot 2024-12-31; one row per customer per month."),
    ("synthetic_transactions_monthly", "txn_count", "int", "transactions", "0 .. 200", "Poisson(lam_i x trend x seasonality; +/-12% cosine seasonality peaking in December). lam_i = 5 + 6*active_member + 1.2*products + young-age term, times lognormal(0,0.25). ~80% of churners decline linearly to 25-60% of baseline over months 6-12 (assumption: leaving customers disengage first); the other 20% show no decline to keep the signal imperfect."),
    ("synthetic_transactions_monthly", "txn_amount", "float", "EUR", "0 .. 50000", "txn_count x average ticket; average ticket = (40 + 0.5*salary/1000) x lognormal(0,0.35) (higher income spends more per transaction)."),
    ("synthetic_transactions_monthly", "atm_txn", "int", "transactions", ">= 0", "Multinomial(txn_count, channel weights). Younger customers lean to app; older customers lean to ATM/branch."),
    ("synthetic_transactions_monthly", "app_txn", "int", "transactions", ">= 0", "As above."),
    ("synthetic_transactions_monthly", "branch_txn", "int", "transactions", ">= 0", "As above. Constraint: atm_txn + app_txn + branch_txn = txn_count."),
    ("synthetic_behavior", "customer_id", "int", "-", "must exist in Kaggle customer_id; unique", "Join key; expected one row per customer."),
    ("synthetic_behavior", "app_logins_30d", "int", "logins / 30 days", "0 .. 100", "Poisson(4 + 12*active_member + young-age term), multiplied by 0.55 for churners (less app usage)."),
    ("synthetic_behavior", "complaints_12m", "int", "complaints", "0 .. 20", "Poisson(0.35 + 0.6*churn + 0.25*[country == Germany]). Assumption: churners complain more; Germany has higher churn in the Kaggle data."),
    ("synthetic_behavior", "customer_service_calls_12m", "int", "calls", ">= complaints_12m, <= 40", "complaints_12m + Poisson(0.8 + 0.4*[products >= 3])."),
    ("synthetic_behavior", "last_txn_date", "date (YYYY-MM-DD)", "day", "2023-12-15 .. 2024-12-31", "Random day (Faker) inside the last month with transactions; customers with no transactions get 2023-12-15."),
    ("synthetic_behavior", "preferred_channel", "string", "-", "{ATM, Mobile App, Branch}", "Channel with most transactions over the 12 months."),
]
KAG = [
    ("kaggle", "customer_id", "int", "-", "unique", "Customer identifier."),
    ("kaggle", "credit_score", "int", "points", "300 .. 850", "Credit score."),
    ("kaggle", "country", "string", "-", "{France, Germany, Spain}", "Country of residence."),
    ("kaggle", "gender", "string", "-", "{Female, Male}", "Gender."),
    ("kaggle", "age", "int", "years", "18 .. 100", "Age."),
    ("kaggle", "tenure", "int", "years", "0 .. 10", "Years with the bank."),
    ("kaggle", "balance", "float", "EUR", ">= 0", "Account balance."),
    ("kaggle", "products_number", "int", "-", "1 .. 4", "Number of bank products."),
    ("kaggle", "credit_card", "int (0/1)", "-", "{0, 1}", "Holds a credit card."),
    ("kaggle", "active_member", "int (0/1)", "-", "{0, 1}", "Active member flag."),
    ("kaggle", "estimated_salary", "float", "EUR", "> 0", "Estimated salary."),
    ("kaggle", "churn", "int (0/1)", "-", "{0, 1}", "Target: customer left the bank."),
]
cols = ["Table", "Column", "Type", "Unit", "Valid range", "Generation logic / business assumption"]
dd_syn = pd.DataFrame(SYN, columns=cols)
dd_kag = pd.DataFrame(KAG, columns=cols)
with pd.ExcelWriter(GEN / "data_dictionary.xlsx") as xw:
    dd_syn.to_excel(xw, sheet_name="Synthetic", index=False)
    dd_kag.to_excel(xw, sheet_name="Kaggle", index=False)
    for ws in xw.book.worksheets:
        for col, wd in zip("ABCDEF", [30, 28, 18, 22, 32, 100]):
            ws.column_dimensions[col].width = wd


def md_table(df):
    esc = lambda x: str(x).replace("|", "/")
    out = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    out += ["| " + " | ".join(esc(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(out)


with open(GEN / "data_dictionary.md", "w", encoding="utf-8") as f:
    f.write("# Data dictionary\n\n## Synthetic data\n\n" + md_table(dd_syn))
    f.write("\n\n## Kaggle base data\n\n" + md_table(dd_kag) + "\n")

print("transactions", tx.shape, "behavior", bh.shape, "injected", len(log))
