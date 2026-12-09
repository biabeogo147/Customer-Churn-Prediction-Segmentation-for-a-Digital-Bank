"""Plot monitoring distributions using ordered bins shared across cohorts."""

from matplotlib import pyplot as plt
from matplotlib.ticker import PercentFormatter


FEATURE_NAMES = {"login_change": "Change in app logins", "transaction_change": "Change in transactions",
                 "inflow_change": "Change in cash inflow"}
COHORT_STYLES = {
    "train": ("December train", "#586174", "o"),
    "normal": ("June normal", "#267487", "s"),
    "telemetry": ("June missing telemetry", "#ae5a18", "^"),
    "financial": ("June financial disruption", "#5848a5", "D"),
}


def plot_distributions(distributions):
    fig, axes = plt.subplots(1, 3, figsize=(10, 3.5), sharey=True, layout="constrained")
    for ax, (feature, title) in zip(axes, FEATURE_NAMES.items()):
        panel = distributions.loc[distributions.feature.eq(feature)]
        for cohort, (label, color, marker) in COHORT_STYLES.items():
            values = panel.loc[panel.cohort.eq(cohort)].sort_values("bin")
            fraction = values.customers.div(values.observed.where(values.observed.gt(0)))
            ax.plot(values.bin, fraction, marker=marker, markersize=3, color=color, label=label)
        ax.set(title=title, xlabel="Ordered interval", xticks=sorted(panel.bin.unique()), ylim=(0, None))
        ax.yaxis.set_major_formatter(PercentFormatter(1))
        ax.grid(axis="y", alpha=.2)
    axes[0].set_ylabel("Share of observed customers")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center", ncols=4, frameon=False, fontsize=8)
    return fig
