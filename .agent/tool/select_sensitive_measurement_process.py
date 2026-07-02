"""Select IQC processes strongly correlated with a target DS category."""

import pandas as pd


def select_sensitive_measurement_process(
    correlation_df: pd.DataFrame,
    min_correlation_score: float = 0.3,
    top_n: int = 10,
) -> pd.DataFrame:
    """Select IQC processes strongly correlated with the target DS category.

    Args:
        correlation_df: Output from correlation_analysis() with
            correlation_score column.
        min_correlation_score: Minimum absolute correlation threshold.
        top_n: Maximum number of processes to return.

    Returns:
        Filtered and ranked DataFrame of sensitive IQC processes.
    """
    if "correlation_score" not in correlation_df.columns:
        raise ValueError("correlation_df must contain 'correlation_score' column")

    filtered = correlation_df[
        correlation_df["correlation_score"].abs() >= min_correlation_score
    ].copy()

    filtered = filtered.sort_values("correlation_score", ascending=False).head(top_n)
    filtered["rank"] = range(1, len(filtered) + 1)

    return filtered.reset_index(drop=True)
