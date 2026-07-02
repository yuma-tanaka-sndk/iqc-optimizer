"""Fetch IQC die-level data from BigQuery."""

from google.cloud import bigquery
import pandas as pd


def query_iqc_bigquery(
    project_id: str,
    dataset: str,
    table: str,
    start_date: str,
    end_date: str,
    fablot: str | None = None,
    wafer: str | None = None,
    iqc_measurement_type: str | None = None,
    iqc_operation_number: str | None = None,
) -> pd.DataFrame:
    """Fetch IQC die-level data from BigQuery.

    Lots are selected by measurement date range. Fablot can optionally
    narrow the results further.

    Args:
        project_id: GCP project ID.
        dataset: BigQuery dataset name.
        table: BigQuery table name.
        start_date: Start date filter, YYYY-MM-DD (required).
        end_date: End date filter, YYYY-MM-DD (required).
        fablot: Fabrication lot identifier (optional additional filter).
        wafer: Wafer identifier (optional).
        iqc_measurement_type: "CDSEM", "HVSEM", or "both" (optional).
        iqc_operation_number: IQC operation number filter (optional).

    Returns:
        DataFrame with columns: fablot, wafer, Global_X, Global_Y,
        iqc_measurement_type, iqc_operation_number, iqc_process_name,
        measurement_parameter, measurement_value, measurement_datetime.
    """
    client = bigquery.Client(project=project_id)

    conditions = [
        "measurement_datetime >= @start_date",
        "measurement_datetime <= @end_date",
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

    if iqc_measurement_type is not None and iqc_measurement_type.upper() != "BOTH":
        conditions.append("iqc_measurement_type = @iqc_measurement_type")
        params.append(
            bigquery.ScalarQueryParameter(
                "iqc_measurement_type", "STRING", iqc_measurement_type.upper()
            )
        )

    if iqc_operation_number is not None:
        conditions.append("iqc_operation_number = @iqc_operation_number")
        params.append(
            bigquery.ScalarQueryParameter("iqc_operation_number", "STRING", iqc_operation_number)
        )

    where_clause = " AND ".join(conditions)

    query = f"""
    SELECT
        fablot,
        wafer,
        Global_X,
        Global_Y,
        iqc_measurement_type,
        iqc_operation_number,
        iqc_process_name,
        measurement_parameter,
        measurement_value,
        measurement_datetime
    FROM `{project_id}.{dataset}.{table}`
    WHERE {where_clause}
    """

    job_config = bigquery.QueryJobConfig(query_parameters=params)
    df = client.query(query, job_config=job_config).to_dataframe()

    required_cols = [
        "fablot", "wafer", "Global_X", "Global_Y",
        "iqc_measurement_type", "iqc_operation_number", "iqc_process_name",
        "measurement_parameter", "measurement_value", "measurement_datetime",
    ]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        raise ValueError(f"Missing required columns in IQC data: {missing}")

    return df
