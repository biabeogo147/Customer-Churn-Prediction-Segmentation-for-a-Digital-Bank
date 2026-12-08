# Customer Feature Dictionary

The snapshot contains 10,000 customers as of 2024-12-31. It joins the complete, unique cleaned monthly grids to the Kaggle profile fields listed below.

Ratios use fractions. Zero denominators and undefined values are written as blank CSV cells. An observed zero login count contributes to coverage and averages. The snapshot preserves missingness for downstream train-only preprocessing.

| Column | Definition | Missing rows |
| --- | --- | ---: |
| `customer_id` | Metadata. The unique Kaggle customer key. | 0 |
| `as_of_date` | Metadata. Snapshot date, 2024-12-31. | 0 |
| `country` | Audit metadata. Country in the Kaggle profile. | 0 |
| `gender` | Audit metadata. Gender in the Kaggle profile. | 0 |
| `login_months_baseline` | Coverage metadata. Number of observed app login counts in June–August, including zeros. | 0 |
| `login_months_3m` | Coverage metadata. Number of observed app login counts in October–December, including zeros. | 0 |
| `age` | Kaggle profile. Age in years. | 0 |
| `tenure` | Kaggle profile. Tenure as recorded in Kaggle. | 0 |
| `credit_score` | Kaggle profile. Credit score. | 0 |
| `products_number` | Kaggle profile. Number of products. | 0 |
| `credit_card` | Kaggle profile. Card ownership flag. | 0 |
| `active_member` | Kaggle profile. Active membership flag. | 0 |
| `balance` | Kaggle profile. EUR balance used to initialize the simulation in January. | 0 |
| `estimated_salary` | Kaggle profile. Estimated salary in EUR. | 0 |
| `recency_days` | RFM. Days between the latest observed transaction in January–December and 31 December. Blank if no transaction was observed. | 0 |
| `transaction_count_3m` | RFM. Total successful transactions in October–December. | 0 |
| `transaction_amount_3m` | RFM. Total successful transaction amount in October–December, in EUR. | 0 |
| `avg_transaction_value_3m` | RFM. October–December transaction amount divided by the total transaction count, in EUR per transaction. | 8 |
| `transaction_count_1m` | Behavior. Successful transactions in December. | 0 |
| `transaction_trend_6m` | Behavior. Ordinary least-squares slope of monthly transaction counts from July through December, in transactions per month. | 0 |
| `inactive_months_3m` | Behavior. Number of months with zero successful transactions in October–December. | 0 |
| `transaction_change` | Behavior. October–December mean monthly transaction count divided by June–August mean, minus one. | 1 |
| `login_change` | Behavior. October–December mean observed logins divided by June–August mean, minus one. Requires at least two observed monthly counts in each window. | 7 |
| `app_share_3m` | Behavior. Successful app transactions divided by total successful transactions in October–December. | 8 |
| `app_share_change` | Behavior. October–December app share minus June–August app share, using window sums. A difference of 0.10 represents 10 percentage points. | 9 |
| `incident_failure_rate` | Service. September failed app attempts divided by all September app attempts. | 473 |
| `app_failure_rate_3m` | Service. Failed app attempts divided by all app attempts in October–December. | 69 |
| `tickets_opened_3m` | Service. Sum of tickets opened from October through December. | 0 |
| `unresolved_issues` | Service. Number of open tickets at the end of December. | 0 |
| `recovery_status` | Service. Eligibility requires September exposure and a count at most 80% of baseline, with June–August mean count at least five and app share at least 0.50. `recovered` means the first October–December month reaching at least 90% of the baseline mean was observed. Other values are `not_recovered` and `not_eligible`. | 0 |
| `monthly_inflow_sum_3m` | Finance. Sum of monthly inflows from October through December, in EUR. | 0 |
| `inflow_change` | Finance. October–December inflow divided by June–August inflow, minus one. | 106 |
| `avg_ending_balance_3m` | Finance. Mean month-end balance from October through December, in EUR. | 0 |
| `ending_balance_delta` | Finance. December minus August month-end balance, in EUR. | 0 |
| `salary_loss_flag` | Finance. One if October–November or November–December both show no salary received, zero otherwise. Blank when fewer than two June–August months show salary received. | 4,742 |
