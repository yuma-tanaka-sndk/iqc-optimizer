# IQC Process Detector Skill

## Objective

Fetch DS and IQC data from BigQuery and identify IQC process steps that are strongly correlated with each DS defect category.

## Input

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
  - both

**Optional:**
- FabLot (additional filter within the date range)
- Wafer

## Wafer ID Mapping

DS data uses CMOS_WAFER_ID (stored as WAFER_ID), IQC data uses ARRAY_WAFER_ID.
These must be linked via the wafer bond mapping:
- Production: BigQuery `process_hist.hist_wafer_bond`
- Demo/local: `demodata/tengo.csv`

## Procedure

1. Call `query_ds_bigquery.py` to fetch DS die-level data from BigQuery.
2. Call `query_iqc_bigquery.py` to fetch IQC die-level data from BigQuery.
3. Call `query_wafer_bond.py` to fetch CMOS-ARRAY wafer ID mapping.
4. Call `get_coordinate_mapping.py` to retrieve the mapping between DS coordinates and IQC coordinates.
5. Call `align_ds_iqc_data.py` to align DS and IQC data at chip level
   (joins via wafer bond mapping + coordinate mapping).
6. Filter DS data using the specified DS category column:
   - `cate1`
   - `cate2`
7. Create a binary target label:
   - 1: chip belongs to the target DS defect category
   - 0: chip does not belong to the target DS defect category
8. Perform correlation analysis between the target DS category and each IQC process/measurement item.
9. Rank IQC process steps by correlation strength.
10. Return the correlated IQC processes.

## Correlation Methods

Use one or more of the following:

- Point-biserial correlation for binary DS category vs continuous IQC value
- Spearman correlation for monotonic relationship
- Mutual information for nonlinear relationship
- Optional model-based feature importance

## Output

Return a ranked table with:

- IQC measurement type
- IQC operation number
- IQC process name
- Measurement parameter
- Correlation score
- P-value, if available
- Sample size
- Rank
