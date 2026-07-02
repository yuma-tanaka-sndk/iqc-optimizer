"""Retrieve DS-IQC coordinate mapping from Excel."""

import pandas as pd


def get_coordinate_mapping(mapping_file_path: str) -> pd.DataFrame:
    """Load DS-IQC coordinate mapping from Excel.

    The mapping file maps DS coordinates (ds_x, ds_y) to IQC coordinates
    (Global_X, Global_Y).

    Args:
        mapping_file_path: Path to BiCS8_chip_coordinate.xlsx.

    Returns:
        DataFrame with columns: ds_x, ds_y, Global_X, Global_Y.
    """
    df = pd.read_excel(mapping_file_path, engine="openpyxl")

    required_cols = ["ds_x", "ds_y", "Global_X", "Global_Y"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        available = list(df.columns)
        raise ValueError(
            f"Missing required columns in coordinate mapping: {missing}. "
            f"Available columns: {available}"
        )

    df = df[required_cols].drop_duplicates().reset_index(drop=True)
    return df
