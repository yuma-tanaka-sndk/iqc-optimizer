"""Fetch CMOS-ARRAY wafer ID mapping from BigQuery or local CSV."""

from google.cloud import bigquery
import pandas as pd


def query_wafer_bond(
    project_id: str,
    dataset: str = "process_hist",
    table: str = "hist_wafer_bond",
    cmos_wafer_ids: list[str] | None = None,
    array_wafer_ids: list[str] | None = None,
) -> pd.DataFrame:
    """Fetch CMOS_WAFER_ID <-> ARRAY_WAFER_ID mapping from BigQuery.

    DS data uses CMOS_WAFER_ID, IQC data uses ARRAY_WAFER_ID.
    This mapping is required to align DS and IQC data at wafer level.

    Args:
        project_id: GCP project ID.
        dataset: BigQuery dataset (default: process_hist).
        table: BigQuery table (default: hist_wafer_bond).
        cmos_wafer_ids: Filter by CMOS wafer IDs (DS side).
        array_wafer_ids: Filter by ARRAY wafer IDs (IQC side).

    Returns:
        DataFrame with columns: CMOS_WAFER_ID, ARRAY_WAFER_ID.
    """
    client = bigquery.Client(project=project_id)

    conditions = []
    params = []

    if cmos_wafer_ids:
        conditions.append("CMOS_WAFER_ID IN UNNEST(@cmos_ids)")
        params.append(
            bigquery.ArrayQueryParameter("cmos_ids", "STRING", cmos_wafer_ids)
        )

    if array_wafer_ids:
        conditions.append("ARRAY_WAFER_ID IN UNNEST(@array_ids)")
        params.append(
            bigquery.ArrayQueryParameter("array_ids", "STRING", array_wafer_ids)
        )

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    query = f"""
    SELECT DISTINCT
        CMOS_WAFER_ID,
        ARRAY_WAFER_ID
    FROM `{project_id}.{dataset}.{table}`
    {where_clause}
    """

    job_config = bigquery.QueryJobConfig(query_parameters=params)
    df = client.query(query, job_config=job_config).to_dataframe()

    required_cols = ["CMOS_WAFER_ID", "ARRAY_WAFER_ID"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in wafer bond data: {missing}")

    return df


def load_wafer_bond_csv(csv_path: str) -> pd.DataFrame:
    """Load CMOS-ARRAY wafer mapping from local CSV (e.g., tengo.csv).

    Args:
        csv_path: Path to CSV with CMOS_WAFER_ID and ARRAY_WAFER_ID columns.

    Returns:
        DataFrame with columns: CMOS_WAFER_ID, ARRAY_WAFER_ID.
    """
    df = pd.read_csv(csv_path)

    required_cols = ["CMOS_WAFER_ID", "ARRAY_WAFER_ID"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in {csv_path}: {missing}")

    return df[required_cols].drop_duplicates()
