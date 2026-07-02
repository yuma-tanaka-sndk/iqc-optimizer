"""Fetch DS die-level data from BigQuery."""

from google.cloud import bigquery
import pandas as pd


def query_ds_bigquery(
    project_id: str,
    dataset: str,
    table: str,
    start_date: str,
    end_date: str,
    fablot: str | None = None,
    wafer: str | None = None,
) -> pd.DataFrame:
    """Fetch DS die-level data from BigQuery.

    Lots are selected by DS test date range. Fablot can optionally narrow
    the results further.

    Args:
        project_id: GCP project ID.
        dataset: BigQuery dataset name.
        table: BigQuery table name.
        start_date: Start date filter, YYYY-MM-DD (required).
        end_date: End date filter, YYYY-MM-DD (required).
        fablot: Fabrication lot identifier (optional additional filter).
        wafer: Wafer identifier (optional).

    Returns:
        DataFrame with columns: fablot, wafer, ds_x, ds_y, cate1, cate2,
        ds_result, fail_flag.
    """
    client = bigquery.Client(project=project_id)

    conditions = [
        "test_date >= @start_date",
        "test_date <= @end_date",
    ]
    params = [
        bigquery.ScalarQueryParameter("start_date", "DATE", start_date),
        bigquery.ScalarQueryParameter("end_date", "DATE", end_date),
    ]

    if fablot is not None:
        conditions.append("fablot = @fablot")
        params.append(bigquery.ScalarQueryParameter("fablot", "STRING", fablot))

    if wafer is not None:
        conditions.append("wafer = @wafer")
        params.append(bigquery.ScalarQueryParameter("wafer", "STRING", wafer))

    where_clause = " AND ".join(conditions)

    query = f"""
    SELECT
        fablot,
        wafer,
        ds_x,
        ds_y,
        cate1,
        cate2,
        ds_result,
        fail_flag
    FROM `{project_id}.{dataset}.{table}`
    WHERE {where_clause}
    """

    job_config = bigquery.QueryJobConfig(query_parameters=params)
    df = client.query(query, job_config=job_config).to_dataframe()

    required_cols = ["fablot", "wafer", "ds_x", "ds_y", "cate1", "cate2", "ds_result", "fail_flag"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in DS data: {missing}")

    return df
