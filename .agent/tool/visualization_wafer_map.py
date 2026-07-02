"""Visualize DS defect hotspots and recommended IQC coordinates on a wafer map."""

import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


def visualization_wafer_map(
    aligned_df: pd.DataFrame,
    recommendation_df: pd.DataFrame,
    target_category: str,
    output_path: str,
) -> str:
    """Generate wafer map visualization.

    Shows:
        - DS defect chips (target category).
        - Existing IQC measurement coordinates.
        - Recommended measurement coordinates.
        - Different markers/colors for each group.

    Args:
        aligned_df: Aligned DS-IQC DataFrame.
        recommendation_df: Recommended coordinate DataFrame.
        target_category: Target DS defect category value.
        output_path: Path to save the PNG.

    Returns:
        Path to the saved visualization file.
    """
    fig, ax = plt.subplots(figsize=(12, 10))

    all_x = aligned_df["Global_X"]
    all_y = aligned_df["Global_Y"]
    ax.scatter(
        all_x, all_y,
        c="lightgray", s=8, alpha=0.3, label="All chips", zorder=1,
    )

    has_target = "is_target" in aligned_df.columns
    if has_target:
        defect_mask = aligned_df["is_target"] == 1
    else:
        for col in ["cate1", "cate2"]:
            if col in aligned_df.columns:
                defect_mask = aligned_df[col] == target_category
                break
        else:
            defect_mask = pd.Series(False, index=aligned_df.index)

    defect_chips = aligned_df[defect_mask]
    if not defect_chips.empty:
        ax.scatter(
            defect_chips["Global_X"], defect_chips["Global_Y"],
            c="red", s=20, alpha=0.6, marker="s",
            label=f"DS defect: {target_category}", zorder=2,
        )

    measured = aligned_df[aligned_df["measurement_status"] == "measured"]
    if not measured.empty:
        ax.scatter(
            measured["Global_X"], measured["Global_Y"],
            c="blue", s=30, alpha=0.5, marker="^",
            label="Existing IQC measurements", zorder=3,
        )

    if not recommendation_df.empty:
        ax.scatter(
            recommendation_df["iqc_x"], recommendation_df["iqc_y"],
            c="lime", s=80, alpha=0.9, marker="*", edgecolors="black",
            linewidths=0.5, label="Recommended coordinates", zorder=4,
        )

        for _, row in recommendation_df.iterrows():
            ax.annotate(
                str(int(row["rank"])),
                (row["iqc_x"], row["iqc_y"]),
                textcoords="offset points", xytext=(5, 5),
                fontsize=7, fontweight="bold",
            )

    ax.set_xlabel("Global_X")
    ax.set_ylabel("Global_Y")
    ax.set_title(
        f"Wafer Map — Recommended IQC Coordinates for '{target_category}'"
    )
    ax.legend(loc="upper right", fontsize=8)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.2)

    plt.tight_layout()
    fig.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close(fig)

    return output_path
