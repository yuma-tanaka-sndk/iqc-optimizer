"""Recommend optimal IQC measurement coordinates."""

import numpy as np
import pandas as pd


def coordinate_recommendation(
    aligned_df: pd.DataFrame,
    sensitive_process_df: pd.DataFrame,
    target_category: str,
    category_column: str,
    top_n: int = 20,
) -> pd.DataFrame:
    """Recommend optimal IQC measurement coordinates.

    Recommends chips that:
        1. Have a high likelihood of the specified DS defect category.
        2. Are located in or near DS defect hotspot regions.
        3. Have not been measured at the correlated IQC process step.
        4. Are expected to improve IQC detection sensitivity.

    Args:
        aligned_df: Aligned DS-IQC DataFrame.
        sensitive_process_df: Sensitive IQC processes from selection step.
        target_category: Target DS defect category value.
        category_column: DS category column ("cate1" or "cate2").
        top_n: Number of coordinates to recommend.

    Returns:
        DataFrame with recommendation columns including rank, coordinates,
        priority_score, and recommendation_reason.
    """
    aligned_df = aligned_df.copy()
    aligned_df["is_target"] = (aligned_df[category_column] == target_category).astype(int)

    unmeasured = aligned_df[aligned_df["measurement_status"] == "not_measured"]
    if unmeasured.empty:
        raise ValueError("No unmeasured chips found — all chips have IQC measurements")

    target_chips = aligned_df[aligned_df["is_target"] == 1]
    if target_chips.empty:
        raise ValueError(
            f"No chips found with {category_column} = '{target_category}'"
        )

    hotspot_coords = target_chips[["Global_X", "Global_Y"]].values

    sensitive_processes = sensitive_process_df[
        ["iqc_measurement_type", "iqc_operation_number", "iqc_process_name", "correlation_score"]
    ].to_dict("records")

    candidates = []

    for _, chip in unmeasured.iterrows():
        chip_x, chip_y = chip["Global_X"], chip["Global_Y"]

        defect_likelihood = _defect_likelihood(
            chip_x, chip_y, aligned_df, category_column, target_category
        )

        hotspot_proximity = _hotspot_proximity(chip_x, chip_y, hotspot_coords)

        best_process = max(sensitive_processes, key=lambda p: p["correlation_score"])
        process_correlation = best_process["correlation_score"]

        priority_score = (
            0.40 * defect_likelihood
            + 0.30 * hotspot_proximity
            + 0.30 * process_correlation
        )

        reason = _build_reason(
            defect_likelihood, hotspot_proximity, best_process, target_category
        )

        candidates.append({
            "fablot": chip["fablot"],
            "wafer": chip["wafer"],
            "ds_x": chip["ds_x"],
            "ds_y": chip["ds_y"],
            "iqc_x": chip["Global_X"],
            "iqc_y": chip["Global_Y"],
            "target_ds_category": target_category,
            "ds_category_column": category_column,
            "iqc_measurement_type": best_process["iqc_measurement_type"],
            "iqc_operation_number": best_process["iqc_operation_number"],
            "correlated_iqc_process": best_process["iqc_process_name"],
            "correlation_score": round(process_correlation, 4),
            "measurement_status": "not_measured",
            "priority_score": round(priority_score, 4),
            "recommendation_reason": reason,
        })

    result_df = pd.DataFrame(candidates)
    result_df = result_df.drop_duplicates(subset=["ds_x", "ds_y", "iqc_x", "iqc_y"])
    result_df = result_df.sort_values("priority_score", ascending=False).head(top_n)
    result_df = result_df.reset_index(drop=True)
    result_df["rank"] = range(1, len(result_df) + 1)

    output_cols = [
        "rank", "fablot", "wafer", "ds_x", "ds_y", "iqc_x", "iqc_y",
        "target_ds_category", "ds_category_column", "iqc_measurement_type",
        "iqc_operation_number", "correlated_iqc_process", "correlation_score",
        "measurement_status", "priority_score", "recommendation_reason",
    ]
    return result_df[output_cols]


def _defect_likelihood(
    x: float,
    y: float,
    aligned_df: pd.DataFrame,
    category_column: str,
    target_category: str,
    radius: float = 3.0,
) -> float:
    """Estimate defect likelihood based on neighboring chips."""
    dx = aligned_df["Global_X"] - x
    dy = aligned_df["Global_Y"] - y
    dist = np.sqrt(dx**2 + dy**2)
    neighbors = aligned_df[dist <= radius]

    if neighbors.empty:
        return 0.0

    return (neighbors[category_column] == target_category).mean()


def _hotspot_proximity(x: float, y: float, hotspot_coords: np.ndarray) -> float:
    """Score proximity to DS defect hotspot (0-1, higher = closer)."""
    if len(hotspot_coords) == 0:
        return 0.0

    distances = np.sqrt(
        (hotspot_coords[:, 0] - x) ** 2 + (hotspot_coords[:, 1] - y) ** 2
    )
    min_dist = distances.min()
    return 1.0 / (1.0 + min_dist)


def _build_reason(
    defect_likelihood: float,
    hotspot_proximity: float,
    best_process: dict,
    target_category: str,
) -> str:
    """Generate a human-readable recommendation reason."""
    parts = []

    if defect_likelihood >= 0.5:
        parts.append(
            f"Located in a high-density region of '{target_category}' defects "
            f"(local defect rate: {defect_likelihood:.0%})"
        )
    elif defect_likelihood >= 0.2:
        parts.append(
            f"Located in a moderate-density region of '{target_category}' defects "
            f"(local defect rate: {defect_likelihood:.0%})"
        )

    if hotspot_proximity >= 0.5:
        parts.append("close to a DS defect hotspot")

    parts.append(
        f"correlated IQC process '{best_process['iqc_process_name']}' "
        f"has correlation score {best_process['correlation_score']:.3f}"
    )

    parts.append("not yet measured at this IQC process step")

    return "; ".join(parts) + "."
