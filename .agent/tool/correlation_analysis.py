"""Analyze correlation between DS defect categories and IQC measurements."""

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.feature_selection import mutual_info_classif


def correlation_analysis(
    aligned_df: pd.DataFrame,
    target_category: str,
    category_column: str,
    method: str = "point_biserial",
) -> pd.DataFrame:
    """Analyze correlation between DS defect category and IQC measurements.

    Creates a binary target (1 = chip belongs to the target DS defect category,
    0 = does not) and computes correlation with each IQC process/measurement
    parameter combination.

    Args:
        aligned_df: Aligned DS-IQC DataFrame.
        target_category: Target DS defect category value.
        category_column: DS category column name ("cate1" or "cate2").
        method: Correlation method — "point_biserial", "spearman",
                "mutual_information", or "all".

    Returns:
        DataFrame with columns: iqc_measurement_type, iqc_operation_number,
        iqc_process_name, measurement_parameter, correlation_score, p_value,
        sample_size, rank.
    """
    if category_column not in aligned_df.columns:
        raise ValueError(f"Category column '{category_column}' not found in data")

    measured = aligned_df[aligned_df["measurement_status"] == "measured"].copy()
    if measured.empty:
        raise ValueError("No measured chips found in aligned data")

    measured["binary_target"] = (measured[category_column] == target_category).astype(int)

    group_cols = [
        "iqc_measurement_type",
        "iqc_operation_number",
        "iqc_process_name",
        "measurement_parameter",
    ]
    results = []

    for group_key, group_df in measured.groupby(group_cols, dropna=False):
        values = pd.to_numeric(group_df["measurement_value"], errors="coerce")
        target = group_df["binary_target"]

        valid_mask = values.notna() & target.notna()
        values_clean = values[valid_mask]
        target_clean = target[valid_mask]

        if len(values_clean) < 10 or target_clean.nunique() < 2:
            continue

        row = dict(zip(group_cols, group_key))
        row["sample_size"] = len(values_clean)

        if method in ("point_biserial", "all"):
            corr, p_val = stats.pointbiserialr(target_clean, values_clean)
            row["correlation_score"] = abs(corr)
            row["p_value"] = p_val
        elif method == "spearman":
            corr, p_val = stats.spearmanr(target_clean, values_clean)
            row["correlation_score"] = abs(corr)
            row["p_value"] = p_val
        elif method == "mutual_information":
            mi = mutual_info_classif(
                values_clean.values.reshape(-1, 1),
                target_clean.values,
                discrete_features=False,
                random_state=42,
            )
            row["correlation_score"] = float(mi[0])
            row["p_value"] = np.nan

        results.append(row)

    if not results:
        raise ValueError(
            f"No valid IQC process groups found for target category "
            f"'{target_category}' in column '{category_column}'"
        )

    result_df = pd.DataFrame(results)
    result_df = result_df.sort_values("correlation_score", ascending=False).reset_index(drop=True)
    result_df["rank"] = range(1, len(result_df) + 1)

    return result_df[
        group_cols + ["correlation_score", "p_value", "sample_size", "rank"]
    ]
