# IQC Measurement Coordinate Optimization Agent

## Capability

Leverage DS chip data in conjunction with IQC chip-level data, including CDSEM and HVSEM, to determine the optimal IQC measurement coordinates for early detection of DS failures.

Perform correlation analysis between DS and IQC data to identify IQC process steps that exhibit strong correlation with specific DS defect categories.

For chips with a high likelihood of exhibiting a specified defect category, identify those that have not been measured at the IQC process steps correlated with that defect category, and recommend their corresponding coordinates as priority IQC measurement locations.

## Data Source Requirements

- DS die-level data must be fetched from BigQuery.
- IQC die-level data must be fetched from BigQuery.
- **Wafer ID mapping**: DS data uses CMOS_WAFER_ID, IQC data uses ARRAY_WAFER_ID. These are different IDs that must be linked via the wafer bond table.
  - Production: BigQuery `process_hist.hist_wafer_bond`
  - Demo/local: `demodata/tengo.csv` (via `--wafer_bond_csv`)
- Coordinate mapping between DS coordinates (DS_X, DS_Y) and IQC coordinates (GLOBAL_X, GLOBAL_Y) must be retrieved from `reference/BiCS8_chip_coordinate.xlsx`.
- BigQuery is the authoritative source for DS and IQC production data.
- Do not use local CSV or manually created data for DS/IQC production data unless explicitly requested by the user.
- IQC_x / IQC_y are provided as Global_X / Global_Y.

## Input

The agent accepts the following inputs:

**Required:**
- DS test period start date (start_date, YYYY-MM-DD)
- DS test period end date (end_date, YYYY-MM-DD)
- Target DS defect category
- DS category column:
  - cate1
  - cate2
- IQC measurement type:
  - CDSEM
  - HVSEM
  - or both

**Optional:**
- FabLot (additional filter within the date range)
- Wafer
- IQC operation number
- Top N recommended coordinates

## Workflow

1. Fetch DS die-level data from BigQuery → `tool/query_ds_bigquery.py`
2. Fetch IQC die-level data from BigQuery → `tool/query_iqc_bigquery.py`
3. Fetch CMOS-ARRAY wafer ID mapping → `tool/query_wafer_bond.py`
4. Retrieve DS-IQC coordinate mapping → `tool/get_coordinate_mapping.py`
5. Align DS and IQC data at chip/die level → `tool/align_ds_iqc_data.py`
   - Join DS.WAFER_ID → wafer_bond.CMOS_WAFER_ID → ARRAY_WAFER_ID → IQC
   - Map DS coordinates to GLOBAL coordinates via coordinate mapping
6. Perform correlation analysis → `tool/correlation_analysis.py`
7. Select sensitive IQC process steps → `tool/select_sensitive_measurement_process.py`
8. Recommend measurement coordinates → `tool/coordinate_recommendation.py`
9. Generate wafer map visualization → `tool/visualization_wafer_map.py`

## Skills

- `skills/Iqc-process-detector.md` — Identify IQC processes correlated with DS defect categories.

## Tools

| Tool | Purpose |
|------|---------|
| `tool/query_ds_bigquery.py` | Fetch DS die-level data from BigQuery |
| `tool/query_iqc_bigquery.py` | Fetch IQC die-level data from BigQuery |
| `tool/query_wafer_bond.py` | Fetch CMOS-ARRAY wafer ID mapping (BigQuery or local CSV) |
| `tool/get_coordinate_mapping.py` | Load DS-IQC coordinate mapping from Excel |
| `tool/align_ds_iqc_data.py` | Align DS and IQC data via wafer bond + coordinate mapping |
| `tool/correlation_analysis.py` | Correlation between DS category and IQC measurements |
| `tool/select_sensitive_measurement_process.py` | Select sensitive IQC processes |
| `tool/coordinate_recommendation.py` | Recommend optimal IQC measurement coordinates |
| `tool/visualization_wafer_map.py` | Generate wafer map visualization |
| `tool/run_iqc_optimizer.py` | End-to-end pipeline script |

## End-to-End Execution

```bash
# Production (wafer bond from BigQuery)
python .agent/tool/run_iqc_optimizer.py \
  --project_id YOUR_PROJECT_ID \
  --ds_dataset YOUR_DS_DATASET \
  --ds_table YOUR_DS_TABLE \
  --iqc_dataset YOUR_IQC_DATASET \
  --iqc_table YOUR_IQC_TABLE \
  --start_date 2025-01-01 \
  --end_date 2025-03-31 \
  --target_category Bridge \
  --category_column cate1 \
  --iqc_measurement_type CDSEM \
  --mapping_file reference/BiCS8_chip_coordinate.xlsx \
  --top_n 20 \
  --output_dir output

# Demo (wafer bond from local CSV)
python .agent/tool/run_iqc_optimizer.py \
  --project_id demo \
  --ds_dataset demo --ds_table demo \
  --iqc_dataset demo --iqc_table demo \
  --start_date 2026-03-01 --end_date 2026-05-31 \
  --target_category 0PRO --category_column cate1 \
  --iqc_measurement_type CDSEM \
  --wafer_bond_csv demodata/tengo.csv \
  --mapping_file reference/BiCS8_chip_coordinate.xlsx \
  --top_n 20 --output_dir output
```

Optionally add `--fablot LOT12345` to filter to a specific lot within the date range.

## Output

The agent must output:

1. Target DS defect category
2. Correlated IQC processes
3. Correlation score for each IQC process
4. Recommended IQC measurement coordinates
5. Priority score
6. Recommendation reason
7. Measurement coverage status
8. CSV file
9. Optional wafer map visualization

## Output Format

The final output table columns:

- rank
- fablot
- wafer
- ds_x
- ds_y
- iqc_x
- iqc_y
- target_ds_category
- ds_category_column
- iqc_measurement_type
- iqc_operation_number
- correlated_iqc_process
- correlation_score
- measurement_status
- priority_score
- recommendation_reason

## Expected Output Files

```
output/
  correlated_iqc_processes.csv
  recommended_measurement_coordinates.csv
  wafer_map_recommendation.png
```

## Correlation Methods

- Point-biserial correlation for binary DS category vs continuous IQC value
- Spearman correlation for monotonic relationship
- Mutual information for nonlinear relationship

## Implementation Notes

- Use Python with pandas for data processing.
- Use google-cloud-bigquery for BigQuery access.
- Use openpyxl for reading Excel coordinate mapping.
- Use scipy or sklearn for correlation/statistical analysis.
- Use matplotlib for wafer map visualization.
- Type hints on all functions.
- Docstrings on all functions.
- Basic validation for input columns with clear error messages.
- Each tool is modular and independently testable.

## Domain Assumptions

- DS defect categories are already available in DS data as `cate1` and `cate2` — do not implement a defect classification model.
- The goal is to use existing DS category labels, identify correlated IQC processes, and recommend unmeasured coordinates for early detection.
- CDSEM and HVSEM are IQC chip-level measurement data.
- DS and IQC coordinate systems may differ — coordinate mapping is mandatory.
- DS data uses CMOS_WAFER_ID (stored as WAFER_ID), IQC data uses ARRAY_WAFER_ID — wafer bond mapping is mandatory to link the two.

## Important Rules

- Do not create a defect classification model.
- Use `cate1` and `cate2` directly as DS defect category labels.
- Always fetch DS and IQC data from BigQuery via the bigquery skill.
- Always use coordinate mapping before aligning DS and IQC data.
- Always explain why each coordinate is recommended.
- Always save the recommendation result as CSV.
