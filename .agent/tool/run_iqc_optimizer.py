"""End-to-end IQC measurement coordinate optimization pipeline."""

import argparse
import os
import sys

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from query_ds_bigquery import query_ds_bigquery
from query_iqc_bigquery import query_iqc_bigquery
from query_wafer_bond import query_wafer_bond, load_wafer_bond_csv
from get_coordinate_mapping import get_coordinate_mapping
from align_ds_iqc_data import align_ds_iqc_data
from correlation_analysis import correlation_analysis
from select_sensitive_measurement_process import select_sensitive_measurement_process
from coordinate_recommendation import coordinate_recommendation
from visualization_wafer_map import visualization_wafer_map


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recommend optimal IQC measurement coordinates for DS defect detection."
    )
    parser.add_argument("--project_id", required=True, help="GCP project ID")
    parser.add_argument("--ds_dataset", required=True, help="BigQuery DS dataset")
    parser.add_argument("--ds_table", required=True, help="BigQuery DS table")
    parser.add_argument("--iqc_dataset", required=True, help="BigQuery IQC dataset")
    parser.add_argument("--iqc_table", required=True, help="BigQuery IQC table")
    parser.add_argument("--start_date", required=True,
                        help="DS test period start date YYYY-MM-DD (required)")
    parser.add_argument("--end_date", required=True,
                        help="DS test period end date YYYY-MM-DD (required)")
    parser.add_argument("--fablot", default=None,
                        help="Fabrication lot identifier (optional filter)")
    parser.add_argument("--wafer", default=None, help="Wafer identifier")
    parser.add_argument("--target_category", required=True, help="Target DS defect category")
    parser.add_argument("--category_column", default="cate1", choices=["cate1", "cate2"],
                        help="DS category column (default: cate1)")
    parser.add_argument("--iqc_measurement_type", default="both",
                        choices=["CDSEM", "HVSEM", "both"],
                        help="IQC measurement type (default: both)")
    parser.add_argument("--iqc_operation_number", default=None,
                        help="IQC operation number filter")
    parser.add_argument("--mapping_file", default="reference/BiCS8_chip_coordinate.xlsx",
                        help="DS-IQC coordinate mapping file")
    parser.add_argument("--wafer_bond_csv", default=None,
                        help="Local CSV for CMOS-ARRAY wafer mapping (e.g., demodata/tengo.csv). "
                             "If not provided, mapping is fetched from BigQuery.")
    parser.add_argument("--bond_dataset", default="process_hist",
                        help="BigQuery dataset for wafer bond table (default: process_hist)")
    parser.add_argument("--bond_table", default="hist_wafer_bond",
                        help="BigQuery table for wafer bond (default: hist_wafer_bond)")
    parser.add_argument("--correlation_method", default="point_biserial",
                        choices=["point_biserial", "spearman", "mutual_information"],
                        help="Correlation method (default: point_biserial)")
    parser.add_argument("--min_correlation", type=float, default=0.3,
                        help="Minimum correlation threshold (default: 0.3)")
    parser.add_argument("--top_n", type=int, default=20,
                        help="Number of coordinates to recommend (default: 20)")
    parser.add_argument("--output_dir", default="output", help="Output directory")
    return parser.parse_args()


def main() -> None:
    args = parse_args()

    os.makedirs(args.output_dir, exist_ok=True)

    # Step 1: Fetch DS data
    lot_label = args.fablot or "all lots"
    print(f"[1/9] Fetching DS data for {lot_label} ({args.start_date} ~ {args.end_date}) ...")
    ds_df = query_ds_bigquery(
        project_id=args.project_id,
        dataset=args.ds_dataset,
        table=args.ds_table,
        start_date=args.start_date,
        end_date=args.end_date,
        fablot=args.fablot,
        wafer=args.wafer,
    )
    print(f"       DS data: {len(ds_df)} rows, {ds_df['WAFER_ID'].nunique()} wafers")

    # Step 2: Fetch IQC data
    print(f"[2/9] Fetching IQC data ({args.iqc_measurement_type}) ...")
    iqc_df = query_iqc_bigquery(
        project_id=args.project_id,
        dataset=args.iqc_dataset,
        table=args.iqc_table,
        start_date=args.start_date,
        end_date=args.end_date,
        fablot=args.fablot,
        wafer=args.wafer,
        iqc_measurement_type=args.iqc_measurement_type,
        iqc_operation_number=args.iqc_operation_number,
    )
    print(f"       IQC data: {len(iqc_df)} rows")

    # Step 3: Fetch wafer bond mapping (CMOS_WAFER_ID <-> ARRAY_WAFER_ID)
    if args.wafer_bond_csv:
        print(f"[3/9] Loading wafer bond mapping from {args.wafer_bond_csv} ...")
        bond_df = load_wafer_bond_csv(args.wafer_bond_csv)
    else:
        print(f"[3/9] Fetching wafer bond mapping from BigQuery ...")
        ds_wafer_ids = ds_df["WAFER_ID"].unique().tolist()
        bond_df = query_wafer_bond(
            project_id=args.project_id,
            dataset=args.bond_dataset,
            table=args.bond_table,
            cmos_wafer_ids=ds_wafer_ids,
        )
    print(f"       Wafer bond entries: {len(bond_df)}")

    # Step 4: Load coordinate mapping
    print(f"[4/9] Loading coordinate mapping from {args.mapping_file} ...")
    coord_df = get_coordinate_mapping(args.mapping_file)
    print(f"       Coordinate mapping entries: {len(coord_df)}")

    # Step 5: Align DS and IQC data
    print("[5/9] Aligning DS and IQC data at chip level ...")
    aligned_df = align_ds_iqc_data(ds_df, iqc_df, bond_df, coord_df)
    measured_count = (aligned_df["measurement_status"] == "measured").sum()
    unmeasured_count = (aligned_df["measurement_status"] == "not_measured").sum()
    print(f"       Aligned: {len(aligned_df)} rows (measured: {measured_count}, unmeasured: {unmeasured_count})")

    # Step 6: Correlation analysis
    print(f"[6/9] Running correlation analysis ({args.correlation_method}) ...")
    corr_df = correlation_analysis(
        aligned_df=aligned_df,
        target_category=args.target_category,
        category_column=args.category_column,
        method=args.correlation_method,
    )
    print(f"       Found {len(corr_df)} IQC process/parameter combinations")

    corr_output = os.path.join(args.output_dir, "correlated_iqc_processes.csv")
    corr_df.to_csv(corr_output, index=False)
    print(f"       Saved: {corr_output}")

    # Step 7: Select sensitive processes
    print(f"[7/9] Selecting sensitive IQC processes (threshold={args.min_correlation}) ...")
    sensitive_df = select_sensitive_measurement_process(
        correlation_df=corr_df,
        min_correlation_score=args.min_correlation,
        top_n=args.top_n,
    )
    if sensitive_df.empty:
        print("       WARNING: No processes above correlation threshold. Lowering to 0.1 ...")
        sensitive_df = select_sensitive_measurement_process(
            correlation_df=corr_df,
            min_correlation_score=0.1,
            top_n=args.top_n,
        )
    print(f"       Selected {len(sensitive_df)} sensitive processes")

    # Step 8: Recommend coordinates
    print(f"[8/9] Recommending top {args.top_n} measurement coordinates ...")
    rec_df = coordinate_recommendation(
        aligned_df=aligned_df,
        sensitive_process_df=sensitive_df,
        target_category=args.target_category,
        category_column=args.category_column,
        top_n=args.top_n,
    )

    rec_output = os.path.join(args.output_dir, "recommended_measurement_coordinates.csv")
    rec_df.to_csv(rec_output, index=False)
    print(f"       Recommended {len(rec_df)} coordinates")
    print(f"       Saved: {rec_output}")

    # Step 9: Visualization
    print("[9/9] Generating wafer map visualization ...")
    viz_output = os.path.join(args.output_dir, "wafer_map_recommendation.png")
    visualization_wafer_map(
        aligned_df=aligned_df,
        recommendation_df=rec_df,
        target_category=args.target_category,
        output_path=viz_output,
    )
    print(f"       Saved: {viz_output}")

    # Summary
    print("\n" + "=" * 60)
    print("IQC Measurement Coordinate Optimization Complete")
    print("=" * 60)
    print(f"  DS test period:    {args.start_date} ~ {args.end_date}")
    print(f"  FabLot:            {args.fablot or 'all lots in period'}")
    print(f"  Wafer:             {args.wafer or 'all'}")
    print(f"  Target category:   {args.target_category} ({args.category_column})")
    print(f"  IQC type:          {args.iqc_measurement_type}")
    print(f"  DS wafers:         {ds_df['WAFER_ID'].nunique()}")
    print(f"  Wafer bonds:       {len(bond_df)}")
    print(f"  Recommendations:   {len(rec_df)}")
    print(f"\nOutput files:")
    print(f"  {corr_output}")
    print(f"  {rec_output}")
    print(f"  {viz_output}")


if __name__ == "__main__":
    main()
