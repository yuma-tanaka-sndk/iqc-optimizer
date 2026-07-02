"""Align DS and IQC data at chip level using wafer bond mapping and coordinate mapping."""

import pandas as pd


def align_ds_iqc_data(
    ds_df: pd.DataFrame,
    iqc_df: pd.DataFrame,
    wafer_bond_df: pd.DataFrame,
    coord_mapping_df: pd.DataFrame,
) -> pd.DataFrame:
    """Align DS and IQC data at chip level.

    DS data uses CMOS_WAFER_ID (stored as WAFER_ID), IQC data uses
    ARRAY_WAFER_ID. The wafer bond mapping links these two ID systems.
    The coordinate mapping converts DS coordinates (DS_X, DS_Y) to IQC
    coordinates (GLOBAL_X, GLOBAL_Y).

    Steps:
        1. Join DS data with wafer bond mapping to obtain ARRAY_WAFER_ID.
        2. Map DS coordinates to IQC coordinates via coordinate mapping.
        3. Left-join with IQC data on ARRAY_WAFER_ID + GLOBAL_X + GLOBAL_Y.
        4. Mark measurement_status as 'measured' or 'not_measured'.

    Args:
        ds_df: DS die-level DataFrame. Required columns:
            WAFER_ID (= CMOS_WAFER_ID), DS_X, DS_Y, CATE1, CATE2.
        iqc_df: IQC die-level DataFrame. Required columns:
            ARRAY_WAFER_ID, GLOBAL_X, GLOBAL_Y, VAL (+ optional OPE_NO).
        wafer_bond_df: Wafer bond mapping. Required columns:
            CMOS_WAFER_ID, ARRAY_WAFER_ID.
        coord_mapping_df: Coordinate mapping. Required columns:
            dsdiex, dsdiey, GLOBAL_X, GLOBAL_Y.

    Returns:
        Aligned chip-level DataFrame with columns from both DS and IQC,
        plus ARRAY_WAFER_ID and measurement_status.
    """
    _validate(ds_df, "DS", ["WAFER_ID", "DS_X", "DS_Y", "CATE1", "CATE2"])
    _validate(iqc_df, "IQC", ["ARRAY_WAFER_ID", "GLOBAL_X", "GLOBAL_Y"])
    _validate(wafer_bond_df, "wafer_bond", ["CMOS_WAFER_ID", "ARRAY_WAFER_ID"])
    _validate(coord_mapping_df, "coord_mapping", ["dsdiex", "dsdiey", "GLOBAL_X", "GLOBAL_Y"])

    # Step 1: DS.WAFER_ID -> ARRAY_WAFER_ID via wafer bond
    bond_map = wafer_bond_df[["CMOS_WAFER_ID", "ARRAY_WAFER_ID"]].drop_duplicates()
    ds_bonded = ds_df.merge(
        bond_map,
        left_on="WAFER_ID",
        right_on="CMOS_WAFER_ID",
        how="inner",
    )
    if ds_bonded.empty:
        raise ValueError(
            "No DS wafers found in wafer bond mapping. "
            "Check that DS WAFER_IDs match CMOS_WAFER_ID in the bond table."
        )

    # Step 2: DS coordinates -> GLOBAL coordinates
    coord_map = coord_mapping_df[["dsdiex", "dsdiey", "GLOBAL_X", "GLOBAL_Y"]].drop_duplicates()
    ds_mapped = ds_bonded.merge(
        coord_map,
        left_on=["DS_X", "DS_Y"],
        right_on=["dsdiex", "dsdiey"],
        how="inner",
    )
    ds_mapped = ds_mapped.drop(columns=["dsdiex", "dsdiey"], errors="ignore")

    # Step 3: Left-join with IQC on ARRAY_WAFER_ID + GLOBAL coordinates
    aligned = ds_mapped.merge(
        iqc_df,
        on=["ARRAY_WAFER_ID", "GLOBAL_X", "GLOBAL_Y"],
        how="left",
        suffixes=("_ds", "_iqc"),
    )

    # Step 4: Mark measurement status
    iqc_val_col = "VAL" if "VAL" in aligned.columns else None
    if iqc_val_col:
        aligned["measurement_status"] = aligned[iqc_val_col].apply(
            lambda x: "not_measured" if pd.isna(x) else "measured"
        )
    else:
        aligned["measurement_status"] = "not_measured"

    return aligned


def _validate(df: pd.DataFrame, name: str, required_cols: list[str]) -> None:
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns in {name} data: {missing}")
