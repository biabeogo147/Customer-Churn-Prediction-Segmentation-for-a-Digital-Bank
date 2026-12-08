"""Compare quarterly retention policies using saved Experiment B test scores."""

import argparse
from itertools import product
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter


HERE = Path(__file__).resolve().parent
BALANCE = "avg_ending_balance_3m"
BASE = (.0025, .20, 6.0)
LEVELS = {"margin": (.00125, .0025, .005), "relative_effect": (.05, .20, .35), "cost_eur": (3., 6., 12.)}
POLICY_NAMES = {
    "no_contact": "No contact",
    "random": "Random contacts",
    "top_risk": "Highest churn risk",
    "positive_expected_net": "Positive expected net",
}
MAX_CONTACTS = 150
RANDOM_TRIALS = 200
RANDOM_SEED = 42
PROBABILITY_TOLERANCE = 1e-15
VALUE_TOLERANCE_EUR = 1e-9


def join_audit_customers(scores, splits, assignments, profiles, features, retention):
    """Reconcile the held-out IDs, calibrated probabilities, outcomes, and segments."""
    if splits.customer_id.isna().any() or not splits.customer_id.is_unique:
        raise ValueError("The split file must identify each customer once.")
    test_ids = set(splits.loc[splits.split.eq("test"), "customer_id"])
    score_columns = ["customer_id", "probability", "actual_churn"]
    scores = scores.loc[scores.experiment.eq("B"), score_columns].set_index("customer_id").sort_index()
    retention = retention.loc[retention.experiment.eq("B")].set_index("customer_id").sort_index()
    for source, frame in [("Classification", scores), ("Retention matrix", retention)]:
        if not test_ids or not frame.index.is_unique or set(frame.index) != test_ids:
            raise ValueError(f"{source} B score IDs must match the complete test split exactly once.")
    if not scores.probability.between(0, 1).all() or not retention.probability.between(0, 1).all():
        raise ValueError("Calibrated probabilities must be finite and in [0, 1].")
    if not np.allclose(scores.probability, retention.probability, rtol=0, atol=PROBABILITY_TOLERANCE):
        raise ValueError("Classification and retention B probabilities do not match within CSV precision.")
    if not scores.actual_churn.isin([0, 1]).all() or not scores.actual_churn.eq(retention.actual_churn).all():
        raise ValueError("Observed B labels must be binary and agree across both saved score files.")

    customers = (
        scores.reset_index()
        .merge(assignments[["customer_id", "cluster_id"]], how="left", on="customer_id", validate="one_to_one")
        .merge(profiles[["cluster_id", "persona"]], how="left", on="cluster_id", validate="many_to_one")
        .merge(features[["customer_id", BALANCE]], how="left", on="customer_id", validate="one_to_one")
    )
    if not customers[["cluster_id", "persona"]].eq(retention[["cluster_id", "persona"]].reset_index(drop=True)).all().all():
        raise ValueError("Each test customer must match the saved segment and profile in the retention matrix.")
    if not np.isfinite(customers[BALANCE]).all():
        raise ValueError(f"Every test customer needs a finite balance in {BALANCE}.")
    return customers


def make_random_draws(population, budget, trials, seed):
    """Sample without replacement within each trial, in canonical customer order."""
    if not 0 <= budget <= MAX_CONTACTS:
        raise ValueError(f"The contact budget must be between 0 and {MAX_CONTACTS}.")
    if trials < 1:
        raise ValueError("The random policy needs at least one draw.")
    rng = np.random.default_rng(seed)
    return np.stack([rng.choice(population, min(population, budget), replace=False) for _ in range(trials)])


def evaluate_policies(customers, margin, relative_effect, cost, budget, random_draws):
    """Compute economic estimates and describe the observed labels in selected lists."""
    if not 0 <= budget <= MAX_CONTACTS:
        raise ValueError(f"The contact budget must be between 0 and {MAX_CONTACTS}.")
    customer_ids = customers.customer_id.to_numpy()
    scores = customers.probability.to_numpy()
    quarter_value = 12 + margin * customers[BALANCE].to_numpy()
    gross = scores * relative_effect * quarter_value
    marginal_net = gross - cost
    # Match the classifier's 12-decimal risk tie rule, then order by customer ID.
    top_risk = np.lexsort((customer_ids, -np.round(scores, 12)))[:budget]
    ranked_net = np.lexsort((customer_ids, -marginal_net))
    positive = ranked_net[marginal_net[ranked_net] > 0][:budget]
    positions = {"no_contact": np.empty(0, dtype=int), "top_risk": top_risk, "positive_expected_net": positive}
    customer_values = customers.assign(
        quarter_value_eur=quarter_value,
        marginal_gross_expected_benefit_eur=gross,
        marginal_net_expected_benefit_eur=marginal_net,
    )
    selected = {policy: customer_values.iloc[rows] for policy, rows in positions.items()}
    random_contacts = np.bincount(random_draws.ravel(), minlength=len(customers)) / len(random_draws)
    random_gross = gross[random_draws].sum(axis=1)
    # Each draw has the same contact cost, so gross and net have the same spread.
    random_sd = random_gross.std(ddof=1) if len(random_draws) > 1 else np.nan
    has_labels = labels_available(customers)

    summaries, cluster_tables = [], []
    for policy in POLICY_NAMES:
        weights = random_contacts if policy == "random" else np.bincount(positions[policy], minlength=len(customers))
        by_cluster = (
            customers[["cluster_id", "persona"]]
            .assign(contacts=weights, gross_expected_benefit_eur=weights * gross,
                    observed_churn_count=weights * customers.actual_churn if has_labels else np.nan)
            .groupby(["cluster_id", "persona"], as_index=False)
            .sum(min_count=1)
        )
        contacts = int(round(by_cluster.contacts.sum()))
        by_cluster["policy"] = policy
        by_cluster["contact_share"] = by_cluster.contacts / (contacts or np.nan)
        by_cluster["contact_cost_eur"] = cost * by_cluster.contacts
        by_cluster["net_expected_benefit_eur"] = by_cluster.gross_expected_benefit_eur - by_cluster.contact_cost_eur
        by_cluster["observed_churn_rate"] = by_cluster.observed_churn_count / by_cluster.contacts.replace(0, np.nan)
        cluster_tables.append(by_cluster)

        main_cluster = by_cluster.sort_values(["contacts", "cluster_id"], ascending=[False, True]).iloc[0]
        observed = by_cluster.observed_churn_count.sum(min_count=1)
        gross_total = by_cluster.gross_expected_benefit_eur.sum()
        summaries.append({
            "policy": policy, "contacts": contacts, "contact_cost_eur": cost * contacts,
            "gross_expected_benefit_eur": gross_total, "net_expected_benefit_eur": gross_total - cost * contacts,
            "observed_churn_count": observed, "observed_churn_rate": observed / (contacts or np.nan),
            "main_cluster_id": main_cluster.cluster_id if contacts else None,
            "main_cluster_persona": main_cluster.persona if contacts else None,
            "main_cluster_share": main_cluster.contact_share if contacts else np.nan,
            "random_net_sd_eur": random_sd if policy == "random" else np.nan,
        })
    summary = pd.DataFrame(summaries).astype({"main_cluster_id": "Int64"})
    return summary, pd.concat(cluster_tables, ignore_index=True), selected


def labels_available(customers):
    return "actual_churn" in customers and bool(customers.actual_churn.isin([0, 1]).all())


def policy_preference(summary):
    values = summary.set_index("policy").net_expected_benefit_eur
    best = values.max()
    tied = [policy for policy in POLICY_NAMES if abs(values[policy] - best) <= VALUE_TOLERANCE_EUR]
    # At zero, leave the budget unused. For other ties, prefer the economic shortlist.
    preferred = next(policy for policy in ("no_contact", "positive_expected_net", "top_risk", "random") if policy in tied)
    return preferred, tied, best


def evaluate_grid(customers, budget, random_draws):
    grid, winner_rows = [], []
    for parameters in product(*LEVELS.values()):
        summary, clusters, selected = evaluate_policies(customers, *parameters, budget, random_draws)
        scenario = dict(zip(LEVELS, parameters))
        preferred, tied, best = policy_preference(summary)
        winner_rows.append({
            **scenario, "preferred_policy": preferred, "tied_best_policies": "|".join(tied),
            "best_net_expected_benefit_eur": best,
            "positive_contacts": summary.loc[summary.policy.eq("positive_expected_net"), "contacts"].item(),
        })
        grid.append(summary.assign(**scenario))
        if parameters == BASE:
            base_clusters, base_selected = clusters, selected

    winners = pd.DataFrame(winner_rows)
    by_scenario = winners.set_index(list(LEVELS)).preferred_policy.to_dict()
    switches = []
    for parameters, current_policy in by_scenario.items():
        for index, (parameter, levels) in enumerate(LEVELS.items()):
            level_index = levels.index(parameters[index])
            if level_index + 1 == len(levels):
                continue
            next_level = levels[level_index + 1]
            neighbor = parameters[:index] + (next_level,) + parameters[index + 1:]
            next_policy = by_scenario[neighbor]
            if next_policy != current_policy:
                switches.append({
                    **dict(zip(LEVELS, parameters)), "changed_parameter": parameter,
                    "from_value": parameters[index], "to_value": next_level,
                    "from_policy": current_policy, "to_policy": next_policy,
                })
    switch_columns = [*LEVELS, "changed_parameter", "from_value", "to_value", "from_policy", "to_policy"]
    full = pd.concat(grid, ignore_index=True)
    return full[[*LEVELS, *summary.columns]], winners, pd.DataFrame(switches, columns=switch_columns), base_clusters, base_selected


def save_figure(winners, destination):
    fig, axes = plt.subplots(1, 3, figsize=(10, 4.3), sharex=True, sharey=True, layout="constrained")
    maximum = winners.best_net_expected_benefit_eur.max()
    for ax, margin in zip(axes, LEVELS["margin"]):
        rows = winners.loc[winners.margin.eq(margin)]
        net = rows.pivot(index="relative_effect", columns="cost_eur", values="best_net_expected_benefit_eur")
        image = ax.imshow(net, origin="lower", cmap="GnBu", aspect="auto", vmin=0, vmax=max(1, maximum))
        for row in rows.itertuples(index=False):
            label = ("No contact" if row.preferred_policy == "no_contact" else
                     f"€{row.best_net_expected_benefit_eur:,.0f}\n{row.positive_contacts} contacts")
            shade = "white" if maximum and row.best_net_expected_benefit_eur > .65 * maximum else "#102e40"
            ax.text(net.columns.get_loc(row.cost_eur), net.index.get_loc(row.relative_effect), label,
                    ha="center", va="center", fontsize=8.5, color=shade)
        ax.set_title(f"Margin {margin:.3%}", fontweight="bold")
        ax.set_xticks(range(len(net.columns)), [f"€{cost:.0f}" for cost in net.columns])
        ax.set_yticks(range(len(net.index)), [f"{effect:.0%}" for effect in net.index])
        ax.tick_params(length=0)
    fig.supxlabel("Cost per outreach")
    fig.supylabel("Assumed relative reduction in churn risk")
    bar = fig.colorbar(image, ax=axes, shrink=.78, format=FuncFormatter(lambda value, _: f"€{value:,.0f}"))
    bar.set_label("Best expected quarterly net benefit")
    with plt.rc_context({"pdf.fonttype": 42}):
        fig.savefig(destination / "retention_sensitivity.pdf")
        fig.savefig(destination / "retention_sensitivity.png", dpi=170)
    plt.close(fig)


def money(amount):
    return f"{'−' if amount < 0 else ''}€{abs(amount):,.2f}"


def save_report(customers, base, winners, switches, destination, budget, trials, seed):
    winner_counts = winners.preferred_policy.value_counts()
    no_contact_count = winner_counts.get("no_contact", 0)
    positive_count = winner_counts.get("positive_expected_net", 0)
    rival_ties = winners.tied_best_policies.str.contains(r"top_risk|random").sum()
    base_winner = winners.loc[winners.margin.eq(BASE[0]) & winners.relative_effect.eq(BASE[1]) & winners.cost_eur.eq(BASE[2])].iloc[0]
    economic = base.loc[base.policy.eq("positive_expected_net")].iloc[0]
    risk = base.loc[base.policy.eq("top_risk")].iloc[0]
    net_difference = economic.net_expected_benefit_eur - risk.net_expected_benefit_eur
    highlights = []
    for factor, group in switches.groupby("changed_parameter", sort=False):
        highlights.append(f"{len(group)} when varying {dict(margin='margin', relative_effect='effect', cost_eur='cost')[factor]}")
    switches_text = ", ".join(highlights) or "none"
    lines = [
        "# Retention policy economics on the Experiment B test set", "",
        f"The audit uses {len(customers):,} held-out customers with {customers.actual_churn.sum():,} observed "
        f"simulated Q1 churn labels ({customers.actual_churn.mean():.1%}). Each ID occurs exactly once in the "
        "Experiment B score file and the Experiment B retention matrix and belongs to the saved test split. "
        f"The saved probabilities agree to an absolute tolerance of {PROBABILITY_TOLERANCE:g} for CSV roundoff. "
        "Each customer also matches a saved cluster and profile and has a 3-month average ending balance.", "",
        "## Quarterly scenario", "",
        "Modeled contribution per retained customer is **€12 + quarterly margin × `avg_ending_balance_3m`**. "
        "Gross expected outreach benefit for a customer is their calibrated churn probability × assumed relative "
        "churn-risk reduction × modeled contribution. Net expected benefit subtracts the cost of each contact. "
        "The balance is a proxy in this contribution model. The resulting value is a quarterly scenario estimate "
        "and the assumed outreach effect has no causal estimate in these data. Observed churn describes the "
        "simulated outcomes among the customers a policy would select. Prevented churn remains unmeasured.", "",
        f"The budget allows up to {budget} contacts. Random and highest-risk outreach use the available capacity. "
        f"Random outreach averages {trials} samples without replacement per draw, using NumPy's seeded "
        f"generator (seed {seed}) and the same draws across all scenarios. Highest-risk outreach ranks on "
        "probabilities rounded to 12 decimals, using ascending customer ID for ties. The economic policy ranks "
        "on net expected benefit, uses ascending customer ID for ties, and contacts only customers with a "
        "strictly positive expected net benefit. Under the model, summing those contact-level gains gives the "
        "maximum expected net benefit within the cap. No contact costs €0 and yields €0 incremental benefit.", "",
        "## Base case", "",
        "Margin is 0.25% per quarter, assumed relative churn-risk reduction is 20%, and contact cost is €6. "
        f"**{POLICY_NAMES[base_winner.preferred_policy]}** has the highest modeled net benefit "
        f"({money(base_winner.best_net_expected_benefit_eur)}). The economic policy adds {money(net_difference)} "
        "in modeled net benefit compared with ranking by churn risk alone.", "",
        "| Policy | Contacts | Cost | Gross expected benefit | Net expected benefit | Observed churn count (rate) | Largest cluster (share) |",
        "|---|---:|---:|---:|---:|---:|---|",
    ]
    for row in base.itertuples(index=False):
        count = f"{row.observed_churn_count:.2f}" if row.policy == "random" else f"{row.observed_churn_count:.0f}"
        observed = f"{count} ({row.observed_churn_rate:.1%})" if row.contacts else "0 (—)"
        cluster = f"{row.main_cluster_id} · {row.main_cluster_persona} ({row.main_cluster_share:.1%})" if row.contacts else "—"
        lines.append(f"| {POLICY_NAMES[row.policy]} | {row.contacts} | {money(row.contact_cost_eur)} | "
                     f"{money(row.gross_expected_benefit_eur)} | {money(row.net_expected_benefit_eur)} | {observed} | {cluster} |")
    lines.extend(["", "The random-policy churn count and cluster shares summarize the average contacts across draws."])
    random_sd = base.loc[base.policy.eq("random"), "random_net_sd_eur"].item()
    if np.isfinite(random_sd):
        lines.extend(["", f"Random outreach's expected net benefit varies across draws with a sample SD of {money(random_sd)}."])
    lines.extend([
        "", "[Base policy totals](base_policy_summary.csv) · [Base breakdown by cluster](base_cluster_breakdown.csv) · "
        "[Base deterministic outreach lists](base_selected_customers.csv)", "",
        "## Sensitivity across 27 scenarios", "",
        "Margins range over 0.125%, 0.25%, and 0.50%. Assumed relative risk reductions are 5%, 20%, and 35%. "
        "Contact costs are €3, €6, and €12.", "",
        f"The preferred policy is positive expected net in **{positive_count}** scenarios and no contact in "
        f"**{no_contact_count}**. Random or highest-risk outreach shares first place in {rival_ties} scenarios. "
        f"Among adjacent settings with the other two inputs fixed, the preferred policy switches in {len(switches)} comparisons "
        f"({switches_text}). The winner CSV lists all ties within €{VALUE_TOLERANCE_EUR:g}, with preference given to no "
        "contact at zero and to the positive-expected-net policy for other ties.", "",
        "[All 108 policy–scenario results](sensitivity_grid.csv) · [Scenario winners and ties](sensitivity_winners.csv) · "
        "[Adjacent scenarios that switch policy](sensitivity_switches.csv)", "",
        "![Expected quarterly net benefit and outreach count for the preferred policy in each scenario](retention_sensitivity.png)", "",
        "[Vector figure](retention_sensitivity.pdf)", "",
        "## Reproduce the audit", "",
        "From the Capstone Project root, run `python 04_model_development/audit_retention.py`.", "",
    ])
    (destination / "REPORT.md").write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, default=HERE / "output")
    parser.add_argument("--features", type=Path, default=HERE.parent / "03_feature_engineering/output/customer_features.csv")
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--budget", type=int, default=MAX_CONTACTS)
    parser.add_argument("--random-trials", type=int, default=RANDOM_TRIALS)
    parser.add_argument("--random-seed", type=int, default=RANDOM_SEED)
    args = parser.parse_args()

    input_dir = args.input_dir
    customers = join_audit_customers(
        pd.read_csv(input_dir / "classification/test_scores.csv", float_precision="round_trip"),
        pd.read_csv(input_dir / "splits.csv"), pd.read_csv(input_dir / "segmentation/assignments.csv"),
        pd.read_csv(input_dir / "segmentation/profiles.csv"), pd.read_csv(args.features, usecols=["customer_id", BALANCE]),
        pd.read_csv(input_dir / "retention/customer_actions.csv", float_precision="round_trip"),
    )
    random_draws = make_random_draws(len(customers), args.budget, args.random_trials, args.random_seed)
    grid, winners, switches, clusters, selected = evaluate_grid(customers, args.budget, random_draws)
    base = grid.loc[grid.margin.eq(BASE[0]) & grid.relative_effect.eq(BASE[1]) & grid.cost_eur.eq(BASE[2])]
    outreach = pd.concat([selected[policy].assign(policy=policy) for policy in ("top_risk", "positive_expected_net")])
    destination = args.output_dir or input_dir / "audit" / "retention"
    destination.mkdir(parents=True, exist_ok=True)
    for name, table in {
        "base_policy_summary": base, "base_cluster_breakdown": clusters, "base_selected_customers": outreach,
        "sensitivity_grid": grid, "sensitivity_winners": winners, "sensitivity_switches": switches,
    }.items():
        table.to_csv(destination / f"{name}.csv", index=False)
    save_figure(winners, destination)
    save_report(customers, base, winners, switches, destination, args.budget, args.random_trials, args.random_seed)
    print(f"Retention audit: {len(customers):,} Experiment B test customers and {len(winners)} scenarios.")


if __name__ == "__main__":
    main()
