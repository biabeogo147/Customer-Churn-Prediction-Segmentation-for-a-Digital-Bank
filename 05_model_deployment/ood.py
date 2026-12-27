"""Out-of-distribution (OOD) detection and fallback scoring guardrails.

All reference bounds and centroid-distance thresholds are fitted strictly on
the saved training partition (split == 'train') so no validation or test
information leaks into runtime screening.
"""

from dataclasses import dataclass
from math import isfinite

import numpy as np
import pandas as pd


BINARY_FEATURES = frozenset({"credit_card", "active_member", "salary_loss_flag"})
CATEGORICAL_FEATURES = frozenset({"recovery_status"})
ALLOWED_RECOVERY_STATUSES = frozenset({"not_eligible", "recovered", "not_recovered"})
RATIO_FEATURES = frozenset({"inflow_change", "transaction_change", "login_change"})
KEY_TELEMETRY_FEATURES = ("login_change", "inflow_change", "transaction_change")

# Hard domain constraints enforced before inference.
DOMAIN_BOUNDS = {
    "age": (18.0, 100.0),
    "tenure": (0.0, 60.0),
    "credit_score": (300.0, 900.0),
    "products_number": (1.0, 10.0),
    "balance": (0.0, None),
    "estimated_salary": (0.0, None),
    "recency_days": (0.0, 366.0),
    "transaction_count_3m": (0.0, None),
    "transaction_amount_3m": (0.0, None),
    "avg_transaction_value_3m": (0.0, None),
    "transaction_count_1m": (0.0, None),
    "inactive_months_3m": (0.0, 3.0),
    "transaction_change": (-1.0, None),
    "login_change": (-1.0, None),
    "app_share_3m": (0.0, 1.0),
    "app_share_change": (-1.0, 1.0),
    "incident_failure_rate": (0.0, 1.0),
    "app_failure_rate_3m": (0.0, 1.0),
    "tickets_opened_3m": (0.0, None),
    "unresolved_issues": (0.0, None),
    "monthly_inflow_sum_3m": (0.0, None),
    "inflow_change": (-1.0, None),
    "avg_ending_balance_3m": (0.0, None),
}


@dataclass(frozen=True)
class FeatureBounds:
    p005: float
    p01: float
    p99: float
    p995: float
    iqr: float


@dataclass(frozen=True)
class OODReference:
    feature_bounds: dict[str, FeatureBounds]
    centroid_distance_p95: float
    centroid_distance_p995: float
    base_rate: float
    train_customers: int
    feature_names: tuple[str, ...]
    cluster_features: tuple[str, ...]


def _nearest_centroid_distances(frame: pd.DataFrame, cluster_pipeline) -> np.ndarray:
    """Compute Euclidean distance to nearest K-Means centroid in scaled space."""
    X = frame[list(cluster_pipeline.feature_names_in_)]
    distances = cluster_pipeline.transform(X)
    return np.asarray(distances, dtype=float).min(axis=1)


def fit_ood_reference(
    train_features: pd.DataFrame,
    feature_names: list[str],
    cluster_pipeline,
    base_rate: float,
) -> OODReference:
    """Estimate empirical OOD bounds strictly from the training partition."""
    bounds: dict[str, FeatureBounds] = {}
    for name in feature_names:
        if name in BINARY_FEATURES or name in CATEGORICAL_FEATURES:
            continue
        series = pd.to_numeric(train_features[name], errors="coerce").dropna()
        if series.empty:
            continue
        q005, q01, q25, q75, q99, q995 = np.quantile(
            series.to_numpy(dtype=float), [0.005, 0.01, 0.25, 0.75, 0.99, 0.995]
        )
        bounds[name] = FeatureBounds(
            p005=float(q005),
            p01=float(q01),
            p99=float(q99),
            p995=float(q995),
            iqr=float(max(q75 - q25, 1e-6)),
        )

    distances = _nearest_centroid_distances(train_features, cluster_pipeline)
    p95, p995 = np.quantile(distances, [0.95, 0.995])
    return OODReference(
        feature_bounds=bounds,
        centroid_distance_p95=float(p95),
        centroid_distance_p995=float(p995),
        base_rate=float(base_rate),
        train_customers=len(train_features),
        feature_names=tuple(feature_names),
        cluster_features=tuple(cluster_pipeline.feature_names_in_),
    )


def summarize_row_ood(row: pd.Series, reference: OODReference, cluster_pipeline) -> dict:
    """Return lightweight OOD diagnostics for an existing snapshot customer."""
    frame = pd.DataFrame([row[list(reference.feature_names)]])
    distance = float(_nearest_centroid_distances(frame, cluster_pipeline)[0])
    flagged = []
    severe_count = 0
    for name, bound in reference.feature_bounds.items():
        val = row.get(name)
        if pd.isna(val):
            continue
        numeric = float(val)
        if numeric < bound.p005 or numeric > bound.p995:
            severe_count += 1
            flagged.append({"feature": name, "value": round(numeric, 4), "severity": "extreme"})
        elif numeric < bound.p01 or numeric > bound.p99:
            flagged.append({"feature": name, "value": round(numeric, 4), "severity": "tail"})

    if distance > reference.centroid_distance_p995 or severe_count >= 3:
        status = "severe_ood"
    elif distance > reference.centroid_distance_p95 or len(flagged) >= 1:
        status = "warning_ood"
    else:
        status = "in_distribution"

    return {
        "status": status,
        "centroid_distance": round(distance, 4),
        "centroid_distance_p95": round(reference.centroid_distance_p95, 4),
        "centroid_distance_p995": round(reference.centroid_distance_p995, 4),
        "flagged_features": flagged,
    }


def score_with_ood_guardrails(
    payload: dict,
    reference: OODReference,
    classifier,
    cluster_pipeline,
    profiles: pd.DataFrame,
) -> dict:
    """Score a feature payload with explicit 4-tier OOD screening and fallback.

    Tiers:
    - in_distribution: calibrated score + cluster assignment + automated scoring.
    - warning_ood: skewed ratios clipped to train [p01, p99] before scoring,
      flagged for human review before outreach.
    - degraded_telemetry: severe missingness in behavioral inputs; abstains from
      automated outreach and surfaces fallback prior alongside raw score.
    - severe_ood: >=3 extreme features, extreme extrapolation, or centroid
      distance > train p99.5; abstains from automated ranking, returns null
      served_probability and fallback_probability = train base rate.
    """
    frame = pd.DataFrame([{name: payload.get(name) for name in reference.feature_names}])
    clipped_frame = frame.copy()

    missing_optional = [
        name for name in reference.feature_names
        if name not in CATEGORICAL_FEATURES and pd.isna(frame.at[0, name])
    ]
    missing_key_telemetry = [name for name in KEY_TELEMETRY_FEATURES if pd.isna(frame.at[0, name])]

    ood_features = []
    extreme_count = 0
    extreme_extrapolation = False

    for name, bound in reference.feature_bounds.items():
        raw_val = frame.at[0, name]
        if pd.isna(raw_val):
            continue
        val = float(raw_val)
        if not isfinite(val):
            raise ValueError(f"Feature '{name}' must be finite.")

        extreme_hi = bound.p995 + 3.0 * bound.iqr
        extreme_lo = bound.p005 - 3.0 * bound.iqr
        if name in RATIO_FEATURES and val > 10.0:
            extreme_extrapolation = True
            extreme_count += 1
            ood_features.append({
                "feature": name,
                "value": round(val, 4),
                "train_p01": round(bound.p01, 4),
                "train_p99": round(bound.p99, 4),
                "reason": "extreme_ratio_spike",
            })
            clipped_frame.at[0, name] = bound.p99
        elif val < extreme_lo or val > extreme_hi:
            extreme_extrapolation = True
            extreme_count += 1
            ood_features.append({
                "feature": name,
                "value": round(val, 4),
                "train_p01": round(bound.p01, 4),
                "train_p99": round(bound.p99, 4),
                "reason": "far_outside_training_range",
            })
            if name in RATIO_FEATURES:
                clipped_frame.at[0, name] = float(np.clip(val, bound.p01, bound.p99))
        elif val < bound.p005 or val > bound.p995:
            extreme_count += 1
            ood_features.append({
                "feature": name,
                "value": round(val, 4),
                "train_p01": round(bound.p01, 4),
                "train_p99": round(bound.p99, 4),
                "reason": "outside_p005_p995",
            })
            if name in RATIO_FEATURES:
                clipped_frame.at[0, name] = float(np.clip(val, bound.p01, bound.p99))
        elif val < bound.p01 or val > bound.p99:
            ood_features.append({
                "feature": name,
                "value": round(val, 4),
                "train_p01": round(bound.p01, 4),
                "train_p99": round(bound.p99, 4),
                "reason": "outside_p01_p99",
            })
            if name in RATIO_FEATURES:
                clipped_frame.at[0, name] = float(np.clip(val, bound.p01, bound.p99))

    raw_prob = float(classifier.predict_proba(frame[list(reference.feature_names)])[0, 1])
    clipped_prob = float(classifier.predict_proba(clipped_frame[list(reference.feature_names)])[0, 1])
    distance = float(_nearest_centroid_distances(frame, cluster_pipeline)[0])
    cluster_id = int(cluster_pipeline.predict(frame[list(reference.cluster_features)])[0])
    persona_row = profiles.loc[cluster_id]

    is_degraded_telemetry = len(missing_key_telemetry) >= 2 or len(missing_optional) >= 4
    is_severe_ood = (
        distance > reference.centroid_distance_p995
        or extreme_count >= 3
        or extreme_extrapolation
    )
    is_warning_ood = (
        not is_severe_ood
        and not is_degraded_telemetry
        and (distance > reference.centroid_distance_p95 or len(ood_features) >= 1)
    )

    if is_severe_ood:
        return {
            "ood_status": "severe_ood",
            "reliability": "low",
            "decision": "abstain_route_to_analyst",
            "automated_action_allowed": False,
            "served_probability": None,
            "raw_model_probability": round(raw_prob, 6),
            "fallback_probability": round(reference.base_rate, 6),
            "cluster_id": None,
            "persona": "Out-of-distribution (unassigned)",
            "recommended_action": (
                "Abstain from automated retention ranking. Log OOD event to monitoring and route "
                "customer to a retention analyst for manual verification."
            ),
            "centroid_distance": round(distance, 4),
            "centroid_distance_p95": round(reference.centroid_distance_p95, 4),
            "centroid_distance_p995": round(reference.centroid_distance_p995, 4),
            "missing_features": missing_optional,
            "ood_features": ood_features,
        }

    if is_degraded_telemetry:
        return {
            "ood_status": "degraded_telemetry",
            "reliability": "low",
            "decision": "manual_review",
            "automated_action_allowed": False,
            "served_probability": None,
            "raw_model_probability": round(raw_prob, 6),
            "fallback_probability": round(reference.base_rate, 6),
            "cluster_id": cluster_id,
            "persona": str(persona_row.persona),
            "recommended_action": (
                "Key behavioral telemetry is missing. Hold automated outreach until upstream "
                "logging coverage is verified."
            ),
            "centroid_distance": round(distance, 4),
            "centroid_distance_p95": round(reference.centroid_distance_p95, 4),
            "centroid_distance_p995": round(reference.centroid_distance_p995, 4),
            "missing_features": missing_optional,
            "ood_features": ood_features,
        }

    if is_warning_ood:
        return {
            "ood_status": "warning_ood",
            "reliability": "medium",
            "decision": "score_with_review_flag",
            "automated_action_allowed": True,
            "served_probability": round(clipped_prob, 6),
            "raw_model_probability": round(raw_prob, 6),
            "fallback_probability": round(reference.base_rate, 6),
            "cluster_id": cluster_id,
            "persona": str(persona_row.persona),
            "recommended_action": (
                f"{persona_row.action} (Boundary OOD detected: skewed ratios clipped to training "
                "p01–p99; verify context before outreach.)"
            ),
            "centroid_distance": round(distance, 4),
            "centroid_distance_p95": round(reference.centroid_distance_p95, 4),
            "centroid_distance_p995": round(reference.centroid_distance_p995, 4),
            "missing_features": missing_optional,
            "ood_features": ood_features,
        }

    return {
        "ood_status": "in_distribution",
        "reliability": "high",
        "decision": "automated_scoring",
        "automated_action_allowed": True,
        "served_probability": round(raw_prob, 6),
        "raw_model_probability": round(raw_prob, 6),
        "fallback_probability": round(reference.base_rate, 6),
        "cluster_id": cluster_id,
        "persona": str(persona_row.persona),
        "recommended_action": str(persona_row.action),
        "centroid_distance": round(distance, 4),
        "centroid_distance_p95": round(reference.centroid_distance_p95, 4),
        "centroid_distance_p995": round(reference.centroid_distance_p995, 4),
        "missing_features": missing_optional,
        "ood_features": [],
    }
