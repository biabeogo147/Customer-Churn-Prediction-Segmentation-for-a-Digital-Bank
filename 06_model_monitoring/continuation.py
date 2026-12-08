"""Continue observed 2024 customer histories under matched monitoring scenarios."""

from dataclasses import dataclass
from pathlib import Path
import runpy

import numpy as np
import pandas as pd
from scipy.special import expit


ROOT = Path(__file__).resolve().parents[1]
KEY = ["customer_id", "month"]
TARGET = "churn_next_quarter_simulated"
EVENT_MONTH = "event_month"
Q1 = ("2025-01", "2025-02", "2025-03")
Q2 = ("2025-04", "2025-05", "2025-06")
PERIODS = pd.period_range(Q1[0], Q2[-1], freq="M")
HISTORICAL_QUARTER = ("2024-10", "2024-11", "2024-12")
CHANNELS = ["atm_txn", "app_txn", "branch_txn"]
SCENARIOS = ("normal", "telemetry", "financial")
monthly_cash_flows = runpy.run_path(str(ROOT / "00_data_generation/generate_synthetic.py"))["monthly_cash_flows"]


@dataclass
class ScenarioHistory:
    transactions: pd.DataFrame
    behavior: pd.DataFrame
    q2_targets: pd.DataFrame
    exposed_ids: tuple = ()


class MatchedCashDraws:
    """Supply customer-aligned draws to the pilot cash-flow generator."""

    def __init__(self, rng, counts):
        self.rng = rng
        self.trial_numbers = np.arange(counts.max(initial=0))
        self.uniforms = rng.random((counts.size, self.trial_numbers.size))

    def binomial(self, counts, probability):
        return ((self.trial_numbers < counts[:, None]) & (self.uniforms < probability[:, None])).sum(axis=1)

    def lognormal(self, mean, sigma, size):
        return self.rng.lognormal(mean, sigma, size)


def _align_targets(targets, customer_ids, months):
    if (
        targets.customer_id.isna().any()
        or targets.customer_id.duplicated().any()
        or set(targets.customer_id) != set(customer_ids)
    ):
        raise ValueError("Targets must contain exactly one row for each customer in the risk set.")
    events = targets.set_index("customer_id").reindex(customer_ids)
    event_present = events[EVENT_MONTH].notna()
    if (
        not events[TARGET].isin([0, 1]).all()
        or not events[TARGET].eq(event_present).all()
        or not events.loc[event_present, EVENT_MONTH].isin(months).all()
    ):
        raise ValueError("An observed target event must have a month in its quarter.")
    return events[EVENT_MONTH]


def _generate_months(transactions, behavior, customers, activity_seed, cash_seed, interrupted_ids=()):
    customer_ids = customers.customer_id.to_numpy()
    historical = transactions.pivot(index="customer_id", columns="month").reindex(customer_ids)
    historical_counts = historical["txn_count"]
    salary_history = historical["salary_received"].sort_index(axis=1).astype(bool)
    last_active = historical_counts.where(historical_counts.gt(0)).stack().groupby(level=0).tail(1).index
    latest_salary = salary_history.stack().reindex(last_active).droplevel("month")
    total_receipts = salary_history.sum(axis=1)
    salary_active = (total_receipts.ge(2) & latest_salary.reindex(customer_ids, fill_value=False)).to_numpy()
    funding_changed = total_receipts.ge(2).to_numpy() & ~salary_active
    interrupted = np.isin(customer_ids, np.asarray(interrupted_ids, dtype=customer_ids.dtype))

    prior_counts = historical_counts[list(HISTORICAL_QUARTER)]
    recent_counts = prior_counts.sum(axis=1).to_numpy()
    # Undo the pilot's seasonal factor when estimating demand from the last observed quarter.
    seasonal = 1 + 0.12 * np.cos((np.arange(12) - 11) / 12 * 2 * np.pi)
    demand_level = (prior_counts / seasonal[-3:]).mean(axis=1).to_numpy()
    recent_app = historical["app_txn"][list(HISTORICAL_QUARTER)].sum(axis=1).to_numpy()
    recent_atm = historical["atm_txn"][list(HISTORICAL_QUARTER)].sum(axis=1).to_numpy()
    usual_app = np.clip(0.75 - (customers.age.to_numpy() - 18) * 0.009, 0.1, 0.8)
    app_probability = (recent_app + 5 * usual_app) / (recent_counts + 5)
    atm_probability = (recent_atm + 1.5) / (recent_counts - recent_app + 5)

    # Payroll inflow is bundled with ordinary credits, so use the smallest observed receipt month.
    observed_payroll = historical["monthly_inflow"].where(salary_history).min(axis=1).fillna(0)
    salary_cents = np.rint(observed_payroll.to_numpy() * 100).astype(np.int64)
    gross_ordinary = historical["txn_amount"] - salary_history.mul(observed_payroll, axis=0)
    average_ticket = ((gross_ordinary.sum(axis=1) + 5 * (40 + customers.set_index("customer_id").estimated_salary / 2000))
                      / (historical_counts.sum(axis=1) - total_receipts + 5)).to_numpy()
    balance = np.rint(historical["ending_balance"]["2024-12"].to_numpy() * 100).astype(np.int64)
    december = behavior.loc[behavior.month.eq("2024-12")].set_index("customer_id").reindex(customer_ids)
    backlog = december.tickets_open_eom.to_numpy(dtype=int)
    incident_exposed = december.app_incident_exposed.to_numpy(dtype=bool)

    activity_rng = np.random.default_rng(activity_seed)
    cash_rng = np.random.default_rng(cash_seed)
    months = []
    for period in PERIODS:
        month = str(period)
        if month == Q2[0]:
            salary_active &= ~interrupted
            funding_changed |= interrupted
        demand = activity_rng.poisson(demand_level * seasonal[period.month - 1]
                                      * activity_rng.lognormal(0, 0.10, len(customer_ids)))
        app_attempts = activity_rng.binomial(demand, app_probability)
        failures = activity_rng.binomial(app_attempts, 0.03)
        app_success = app_attempts - failures
        other_success = demand - app_attempts + activity_rng.binomial(failures, 0.15)
        atm_success = activity_rng.binomial(other_success, atm_probability)
        completed = app_success + other_success
        incoming, outgoing, balance, salary_received = monthly_cash_flows(
            completed, balance, salary_active, funding_changed, salary_cents, average_ticket,
            MatchedCashDraws(cash_rng, completed),
        )
        last_day = np.ceil(period.days_in_month * activity_rng.random(len(customer_ids))
                           ** (1 / np.maximum(completed, 1))).astype(int).clip(1, period.days_in_month)
        last_date = (period.start_time + pd.to_timedelta(last_day - 1, unit="D")).strftime("%Y-%m-%d").to_numpy(object)
        last_date[completed == 0] = None
        logins = activity_rng.poisson(0.2 + 2 * app_probability + 1.5 * app_attempts)
        opened = activity_rng.binomial(failures, 0.25) + activity_rng.poisson(0.07, len(customer_ids))
        closed = activity_rng.binomial(backlog + opened, 0.78)
        backlog = backlog + opened - closed
        keys = {"customer_id": customer_ids, "month": month}
        months.append((
            pd.DataFrame({
                **keys, "txn_count": completed, "txn_amount": (incoming + outgoing) / 100,
                "atm_txn": atm_success, "app_txn": app_success, "branch_txn": other_success - atm_success,
                "last_txn_date": last_date, "monthly_inflow": incoming / 100, "monthly_outflow": outgoing / 100,
                "ending_balance": balance / 100, "salary_received": salary_received,
            }),
            pd.DataFrame({
                **keys, "app_incident_exposed": incident_exposed, "app_attempts": app_attempts,
                "app_failures": failures, "app_logins": logins, "tickets_opened": opened,
                "tickets_closed": closed, "tickets_open_eom": backlog, "app_logins_missing": False,
            }),
        ))
    return months


def _decline(previous, recent):
    change = np.divide(recent, previous, out=np.ones(len(previous)), where=previous > 0)
    return (1 - change).clip(0, 1)


def _simulate_q2(transactions, new_months, q1_events, rng):
    ids = q1_events.index
    at_risk = q1_events.isna().to_numpy()
    rng = np.random.default_rng(rng)
    customer_effect = rng.normal(0, .75, len(ids))
    event = np.full(len(ids), None, dtype=object)
    earlier = transactions.loc[transactions.month.isin(HISTORICAL_QUARTER)]
    columns = ["txn_count", "monthly_inflow"]
    historical = earlier.pivot(index="customer_id", columns="month", values=columns).reindex(ids)
    historical_months = list(HISTORICAL_QUARTER)
    transaction_counts = np.column_stack([historical["txn_count"][historical_months],
                                          *[month[0].txn_count for month in new_months]])
    inflows = np.column_stack([historical["monthly_inflow"][historical_months],
                              *[month[0].monthly_inflow for month in new_months]])
    for index, month in enumerate(Q2):
        previous, recent = slice(index, index + 3), slice(index + 3, index + 6)
        inflow_loss = _decline(inflows[:, previous].sum(axis=1), inflows[:, recent].sum(axis=1))
        transaction_loss = _decline(transaction_counts[:, previous].sum(axis=1), transaction_counts[:, recent].sum(axis=1))
        backlog = (new_months[index + 2][1].tickets_open_eom.to_numpy() / 3).clip(0, 1)
        logit = -3.6 + inflow_loss + .75 * transaction_loss + .5 * backlog + customer_effect
        hazard = expit(logit + rng.normal(0, .4, len(ids)))
        exited = at_risk & (rng.random(len(ids)) < hazard)
        event[exited] = month
        at_risk &= ~exited

    eligible = q1_events.isna().to_numpy()
    return pd.DataFrame({
        "customer_id": ids[eligible], TARGET: pd.notna(event[eligible]).astype(int), EVENT_MONTH: event[eligible],
    })


def _observed_history(transactions, behavior, months, q1_events, q2_targets, exposed_ids=()):
    # Keep the event month's activity and discard the later counterfactual activity.
    events = q1_events.combine_first(q2_targets.set_index("customer_id")[EVENT_MONTH]).fillna(Q2[-1])
    observed_transactions = []
    observed_behavior = []
    for txn, logs in months:
        observed = txn.month.le(events.reindex(txn.customer_id).to_numpy())
        observed_transactions.append(txn.loc[observed])
        observed_behavior.append(logs.loc[observed])
    return ScenarioHistory(
        pd.concat([transactions, *observed_transactions]).sort_values(KEY, ignore_index=True),
        pd.concat([behavior, *observed_behavior]).sort_values(KEY, ignore_index=True),
        q2_targets,
        exposed_ids,
    )


def simulate_extension(transactions, behavior, profiles, q1_targets, seed=202504, scenarios=SCENARIOS):
    """Return full 2024–2025 observed histories and true Q2 outcomes by scenario."""
    requested = set(scenarios)
    if not requested or requested - set(SCENARIOS):
        raise ValueError(f"Choose monitoring scenarios from {', '.join(SCENARIOS)}.")
    customers = profiles.sort_values("customer_id")
    if customers.empty or customers.customer_id.isna().any() or customers.customer_id.duplicated().any():
        raise ValueError("Profiles must have nonmissing, unique customer IDs.")
    ids = customers.customer_id.to_numpy()
    q1_events = _align_targets(q1_targets, ids, Q1)
    if not transactions.month.between("2024-01", "2024-12").all() or not behavior.month.between("2024-01", "2024-12").all():
        raise ValueError("The scenario continuation requires the authoritative 2024 monthly tables.")

    activity_seed, cash_seed, event_seed, telemetry_seed, financial_seed = np.random.SeedSequence(seed).spawn(5)
    normal_months = _generate_months(transactions, behavior, customers, activity_seed, cash_seed)
    q2_targets = _simulate_q2(transactions, normal_months, q1_events, event_seed)
    histories = {}
    if requested.intersection(("normal", "telemetry")):
        normal = _observed_history(transactions, behavior, normal_months, q1_events, q2_targets)
        if "normal" in requested:
            histories["normal"] = normal
        if "telemetry" in requested:
            survivors = q2_targets.customer_id.to_numpy()
            exposed = np.random.default_rng(telemetry_seed).choice(
                survivors, size=round(0.20 * len(survivors)), replace=False,
            )
            mask = normal.behavior.month.isin(Q2[:2]) & normal.behavior.customer_id.isin(exposed)
            observed_behavior = normal.behavior.assign(
                app_logins=normal.behavior.app_logins.mask(mask),
                app_logins_missing=normal.behavior.app_logins_missing | mask,
            )
            histories["telemetry"] = ScenarioHistory(
                normal.transactions, observed_behavior, normal.q2_targets, tuple(sorted(exposed)),
            )
    if "financial" in requested:
        q1_receipts = np.stack([month[0].salary_received.to_numpy() for month in normal_months[:3]]).sum(axis=0)
        eligible = ids[q1_events.isna().to_numpy() & (q1_receipts >= 2)]
        exposed = np.random.default_rng(financial_seed).choice(
            eligible, size=round(0.15 * len(eligible)), replace=False,
        )
        financial_months = _generate_months(transactions, behavior, customers, activity_seed, cash_seed, exposed)
        financial_targets = _simulate_q2(transactions, financial_months, q1_events, event_seed)
        histories["financial"] = _observed_history(
            transactions, behavior, financial_months, q1_events, financial_targets, tuple(sorted(exposed)),
        )
    return histories


def validate_continuation(history, profiles, q1_targets):
    """Validate monthly keys, observation timing and reconciliations through each event month."""
    transactions, behavior = history.transactions, history.behavior
    ids = profiles.customer_id.sort_values().to_numpy()
    q1_events = _align_targets(q1_targets, ids, Q1)
    q2_events = _align_targets(history.q2_targets, ids[q1_events.isna().to_numpy()], Q2)
    final_month = q1_events.combine_first(q2_events).fillna(Q2[-1])
    expected = pd.MultiIndex.from_product([ids, pd.period_range("2024-01", Q2[-1], freq="M").astype(str)], names=KEY)
    expected = expected[expected.get_level_values("month") <= final_month.reindex(expected.get_level_values("customer_id")).to_numpy()]
    if (
        not pd.MultiIndex.from_frame(transactions[KEY]).sort_values().equals(expected)
        or not pd.MultiIndex.from_frame(behavior[KEY]).sort_values().equals(expected)
    ):
        raise ValueError("Monthly tables must contain exactly the observed rows through each event month.")
    transactions = transactions.sort_values(KEY, ignore_index=True)
    behavior = behavior.sort_values(KEY, ignore_index=True)
    if not transactions.txn_count.eq(transactions[CHANNELS].sum(axis=1)).all():
        raise ValueError("Successful transactions must equal the sum across channels.")
    if not behavior.app_attempts.eq(transactions.app_txn + behavior.app_failures).all():
        raise ValueError("App attempts must reconcile with app successes and failures.")
    if not behavior.app_logins.isna().eq(behavior.app_logins_missing).all():
        raise ValueError("The missing telemetry flag must agree with the observed app logins.")
    start_backlog = behavior.groupby("customer_id").tickets_open_eom.shift(fill_value=0)
    if not (start_backlog + behavior.tickets_opened - behavior.tickets_closed).eq(behavior.tickets_open_eom).all():
        raise ValueError("Support backlog must reconcile between months.")
    amounts = transactions[["txn_amount", "monthly_inflow", "monthly_outflow", "ending_balance"]].mul(100)
    if not np.isfinite(amounts).all().all() or not np.isclose(amounts, amounts.round(), atol=1e-6, rtol=0).all():
        raise ValueError("Cash flows and balances must be finite and measured to the cent.")
    money = amounts.round().astype(np.int64)
    opening = money.groupby(transactions.customer_id).ending_balance.shift(fill_value=0)
    january = transactions.month.eq("2024-01")
    profile_balances = profiles.set_index("customer_id").balance
    opening.loc[january] = transactions.loc[january, "customer_id"].map(profile_balances).mul(100).round().astype(np.int64)
    if not money.txn_amount.eq(money.monthly_inflow + money.monthly_outflow).all():
        raise ValueError("Gross amounts must reconcile with inflow and outflow.")
    if not money.ending_balance.eq(opening + money.monthly_inflow - money.monthly_outflow).all():
        raise ValueError("Closing balances must reconcile between months.")
