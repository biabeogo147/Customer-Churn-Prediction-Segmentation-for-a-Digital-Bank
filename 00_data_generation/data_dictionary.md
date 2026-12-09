# Data dictionary

This dictionary is retained for the original generator version. The adjacent Excel workbook describes the same historical version. Use the [current Silent Churn data dictionary](../data/data_dictionary.md) for the active pipeline.

## Synthetic data

| Table | Column | Type | Unit | Valid range | Generation logic / business assumption |
|---|---|---|---|---|---|
| synthetic_transactions_monthly | customer_id | int | - | must exist in Kaggle customer_id | Join key to the Kaggle table. |
| synthetic_transactions_monthly | month | string (YYYY-MM) | month | 2024-01 .. 2024-12 | 12 months before snapshot 2024-12-31; one row per customer per month. |
| synthetic_transactions_monthly | txn_count | int | transactions | 0 .. 200 | Poisson(lam_i x trend x seasonality; +/-12% cosine seasonality peaking in December). lam_i = 5 + 6*active_member + 1.2*products + young-age term, times lognormal(0,0.25). ~80% of churners decline linearly to 25-60% of baseline over months 6-12 (assumption: leaving customers disengage first); the other 20% show no decline to keep the signal imperfect. |
| synthetic_transactions_monthly | txn_amount | float | EUR | 0 .. 50000 | txn_count x average ticket; average ticket = (40 + 0.5*salary/1000) x lognormal(0,0.35) (higher income spends more per transaction). |
| synthetic_transactions_monthly | atm_txn | int | transactions | >= 0 | Multinomial(txn_count, channel weights). Younger customers lean to app; older customers lean to ATM/branch. |
| synthetic_transactions_monthly | app_txn | int | transactions | >= 0 | As above. |
| synthetic_transactions_monthly | branch_txn | int | transactions | >= 0 | As above. Constraint: atm_txn + app_txn + branch_txn = txn_count. |
| synthetic_behavior | customer_id | int | - | must exist in Kaggle customer_id; unique | Join key; expected one row per customer. |
| synthetic_behavior | app_logins_30d | int | logins / 30 days | 0 .. 100 | Poisson(4 + 12*active_member + young-age term), multiplied by 0.55 for churners (less app usage). |
| synthetic_behavior | complaints_12m | int | complaints | 0 .. 20 | Poisson(0.35 + 0.6*churn + 0.25*[country == Germany]). Assumption: churners complain more; Germany has higher churn in the Kaggle data. |
| synthetic_behavior | customer_service_calls_12m | int | calls | >= complaints_12m, <= 40 | complaints_12m + Poisson(0.8 + 0.4*[products >= 3]). |
| synthetic_behavior | last_txn_date | date (YYYY-MM-DD) | day | 2023-12-15 .. 2024-12-31 | Random day (Faker) inside the last month with transactions; customers with no transactions get 2023-12-15. |
| synthetic_behavior | preferred_channel | string | - | {ATM, Mobile App, Branch} | Channel with most transactions over the 12 months. |

## Kaggle base data

| Table | Column | Type | Unit | Valid range | Generation logic / business assumption |
|---|---|---|---|---|---|
| kaggle | customer_id | int | - | unique | Customer identifier. |
| kaggle | credit_score | int | points | 300 .. 850 | Credit score. |
| kaggle | country | string | - | {France, Germany, Spain} | Country of residence. |
| kaggle | gender | string | - | {Female, Male} | Gender. |
| kaggle | age | int | years | 18 .. 100 | Age. |
| kaggle | tenure | int | years | 0 .. 10 | Years with the bank. |
| kaggle | balance | float | EUR | >= 0 | Account balance. |
| kaggle | products_number | int | - | 1 .. 4 | Number of bank products. |
| kaggle | credit_card | int (0/1) | - | {0, 1} | Holds a credit card. |
| kaggle | active_member | int (0/1) | - | {0, 1} | Active member flag. |
| kaggle | estimated_salary | float | EUR | > 0 | Estimated salary. |
| kaggle | churn | int (0/1) | - | {0, 1} | Target: customer left the bank. |
