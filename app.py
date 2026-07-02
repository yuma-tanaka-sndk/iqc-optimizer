"""Streamlit UI for IQC Measurement Coordinate Optimization."""

import os
from datetime import date, datetime

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
import streamlit as st

WORKSPACE = os.path.dirname(os.path.abspath(__file__))
DEMODATA = os.path.join(WORKSPACE, "demodata")
REFERENCE = os.path.join(WORKSPACE, "reference")

# ---------------------------------------------------------------------------
# Data loading helpers
# ---------------------------------------------------------------------------

@st.cache_data
def load_demo_ds():
    return pd.read_csv(os.path.join(DEMODATA, "DS_cate.csv"), parse_dates=["DSENDDATE"])

@st.cache_data
def load_demo_iqc():
    return pd.read_csv(os.path.join(DEMODATA, "ST3SEM CD5.csv"))

@st.cache_data
def load_demo_bond():
    return pd.read_csv(os.path.join(DEMODATA, "tengo.csv"))

@st.cache_data
def load_coord_mapping():
    coord = pd.read_excel(
        os.path.join(REFERENCE, "BiCS8_chip_coordinate.xlsx"), engine="openpyxl"
    )
    return coord[coord["PRODGRP_ID"] == "A6YU6"][
        ["dsdiex", "dsdiey", "GLOBAL_X", "GLOBAL_Y"]
    ].drop_duplicates()

def parse_uploaded_csv(uploaded_file, date_cols=None):
    if uploaded_file is None:
        return None
    df = pd.read_csv(uploaded_file, parse_dates=date_cols or [])
    return df

# ---------------------------------------------------------------------------
# Analysis functions
# ---------------------------------------------------------------------------

def filter_ds_by_period(ds: pd.DataFrame, start: date, end: date) -> pd.DataFrame:
    if "DSENDDATE" not in ds.columns:
        return ds
    mask = (ds["DSENDDATE"].dt.date >= start) & (ds["DSENDDATE"].dt.date <= end)
    return ds[mask].copy()


def align_data(
    ds: pd.DataFrame,
    iqc: pd.DataFrame,
    bond: pd.DataFrame,
    coord: pd.DataFrame,
) -> pd.DataFrame:
    bond_map = bond[["CMOS_WAFER_ID", "ARRAY_WAFER_ID"]].drop_duplicates()
    ds_bonded = ds.merge(bond_map, left_on="WAFER_ID", right_on="CMOS_WAFER_ID", how="inner")
    ds_mapped = ds_bonded.merge(
        coord, left_on=["DS_X", "DS_Y"], right_on=["dsdiex", "dsdiey"], how="inner"
    ).drop(columns=["dsdiex", "dsdiey"], errors="ignore")

    aligned = ds_mapped.merge(
        iqc, on=["ARRAY_WAFER_ID", "GLOBAL_X", "GLOBAL_Y"], how="left",
    )
    aligned["measurement_status"] = aligned["VAL"].apply(
        lambda x: "not_measured" if pd.isna(x) else "measured"
    )
    return aligned


def compute_correlation(aligned: pd.DataFrame, target_category: str, category_column: str):
    aligned = aligned.copy()
    aligned["is_target"] = (aligned[category_column] == target_category).astype(int)

    measured = aligned[aligned["measurement_status"] == "measured"].copy()
    if len(measured) < 5:
        return None, None, None, None

    corr_pb, p_pb = stats.pointbiserialr(measured["is_target"], measured["VAL"])
    corr_sp, p_sp = stats.spearmanr(measured["is_target"], measured["VAL"])
    return corr_pb, p_pb, corr_sp, p_sp


def compute_position_stats(
    aligned: pd.DataFrame, target_category: str, category_column: str
) -> pd.DataFrame:
    aligned = aligned.copy()
    aligned["is_target"] = (aligned[category_column] == target_category).astype(int)

    pos = aligned.groupby(["GLOBAL_X", "GLOBAL_Y"]).agg(
        total_chips=("is_target", "count"),
        target_count=("is_target", "sum"),
        has_measurement=("VAL", lambda s: s.notna().any()),
    ).reset_index()
    pos["target_rate"] = pos["target_count"] / pos["total_chips"]
    return pos


def score_and_rank(
    pos_stats: pd.DataFrame, coord: pd.DataFrame, top_n: int
) -> pd.DataFrame:
    measured_positions = pos_stats[pos_stats["has_measurement"]][
        ["GLOBAL_X", "GLOBAL_Y"]
    ].values
    candidates = pos_stats[
        (~pos_stats["has_measurement"]) & (pos_stats["target_count"] > 0)
    ].copy()

    if candidates.empty:
        return pd.DataFrame()

    hotspot_coords = pos_stats[pos_stats["target_count"] > 0][
        ["GLOBAL_X", "GLOBAL_Y"]
    ].values

    def _min_dist(x, y, ref):
        if len(ref) == 0:
            return 0.0
        return np.sqrt(((ref[:, 0] - x) ** 2 + (ref[:, 1] - y) ** 2)).min()

    candidates["hotspot_prox"] = candidates.apply(
        lambda r: 1 / (1 + _min_dist(r["GLOBAL_X"], r["GLOBAL_Y"], hotspot_coords)),
        axis=1,
    )
    candidates["coverage_dist"] = candidates.apply(
        lambda r: _min_dist(r["GLOBAL_X"], r["GLOBAL_Y"], measured_positions),
        axis=1,
    )

    for col in ["target_rate", "hotspot_prox", "coverage_dist"]:
        rng = candidates[col].max() - candidates[col].min()
        candidates[f"{col}_n"] = (
            (candidates[col] - candidates[col].min()) / rng if rng > 0 else 0
        )

    candidates["priority_score"] = (
        0.40 * candidates["target_rate_n"]
        + 0.30 * candidates["hotspot_prox_n"]
        + 0.30 * candidates["coverage_dist_n"]
    )

    candidates = candidates.sort_values("priority_score", ascending=False).head(top_n)
    candidates["rank"] = range(1, len(candidates) + 1)

    candidates = candidates.merge(
        coord, on=["GLOBAL_X", "GLOBAL_Y"], how="left",
    )

    return candidates[
        ["rank", "dsdiex", "dsdiey", "GLOBAL_X", "GLOBAL_Y",
         "target_rate", "target_count", "total_chips",
         "hotspot_prox", "coverage_dist", "priority_score"]
    ].rename(columns={"dsdiex": "DS_X", "dsdiey": "DS_Y"})


def make_wafer_map(
    pos_stats: pd.DataFrame,
    recommendations: pd.DataFrame,
    target_category: str,
    corr_val: float | None,
):
    fig, ax = plt.subplots(figsize=(10, 8))

    ax.scatter(
        pos_stats["GLOBAL_X"], pos_stats["GLOBAL_Y"],
        c="lightgray", s=12, alpha=0.3, label="All positions", zorder=1,
    )

    target_pos = pos_stats[pos_stats["target_count"] > 0]
    sc = ax.scatter(
        target_pos["GLOBAL_X"], target_pos["GLOBAL_Y"],
        c=target_pos["target_rate"], cmap="Reds", s=35, alpha=0.7, marker="s",
        vmin=0, vmax=target_pos["target_rate"].max() if len(target_pos) else 1,
        label=f"{target_category} positions", zorder=2,
        edgecolors="darkred", linewidths=0.3,
    )
    plt.colorbar(sc, ax=ax, label=f"{target_category} rate", shrink=0.6)

    meas = pos_stats[pos_stats["has_measurement"]]
    ax.scatter(
        meas["GLOBAL_X"], meas["GLOBAL_Y"],
        c="dodgerblue", s=45, alpha=0.6, marker="^",
        label="Existing measurements", zorder=3,
        edgecolors="navy", linewidths=0.3,
    )

    if not recommendations.empty:
        ax.scatter(
            recommendations["GLOBAL_X"], recommendations["GLOBAL_Y"],
            c="lime", s=110, alpha=0.9, marker="*",
            edgecolors="black", linewidths=0.6,
            label="Recommended", zorder=4,
        )
        for _, r in recommendations.iterrows():
            ax.annotate(
                str(int(r["rank"])),
                (r["GLOBAL_X"], r["GLOBAL_Y"]),
                textcoords="offset points", xytext=(5, 5),
                fontsize=7, fontweight="bold",
            )

    corr_text = f"r={corr_val:.3f}" if corr_val is not None else ""
    ax.set_title(f"Recommended Coordinates for {target_category} Detection  {corr_text}")
    ax.set_xlabel("GLOBAL_X")
    ax.set_ylabel("GLOBAL_Y")
    ax.legend(loc="upper left", fontsize=8)
    ax.set_aspect("equal")
    ax.grid(True, alpha=0.2)
    plt.tight_layout()
    return fig


# ---------------------------------------------------------------------------
# Streamlit UI
# ---------------------------------------------------------------------------

st.set_page_config(page_title="IQC Optimizer", layout="wide")
st.title("IQC Measurement Coordinate Optimizer")

with st.sidebar:
    st.header("Data Source")
    data_source = st.radio(
        "Select data source",
        ["Demo (built-in sample data)", "Upload CSV files"],
        index=0,
    )

    st.divider()
    st.header("Parameters")

    st.subheader("Data Period (Required)")
    start_date = st.date_input("Start date", value=date(2026, 3, 1))
    end_date = st.date_input("End date", value=date(2026, 5, 31))

    st.subheader("Target Category (Required)")
    failure_category = st.text_input("Failure category", value="0PRO")
    category_column = st.selectbox("Category column", ["CATE1", "CATE2"], index=0)

    st.subheader("IQC Options")
    iqc_ope_no = st.text_input("IQC ope_no (optional)", value="")

    st.subheader("Additional Filters")
    fablot = st.text_input("FabLot (optional)", value="")
    wafer = st.text_input("Wafer (optional)", value="")

    st.subheader("Analysis Settings")
    top_n = st.number_input("Top N recommendations", min_value=1, max_value=100, value=20)

    run_button = st.button("Run Optimization", type="primary", use_container_width=True)

# ---------------------------------------------------------------------------
# Upload area (shown only in Upload mode)
# ---------------------------------------------------------------------------

ds_raw = None
iqc_raw = None
bond_raw = None

if data_source == "Upload CSV files":
    st.subheader("Upload Data Files")

    ucol1, ucol2, ucol3 = st.columns(3)
    with ucol1:
        st.markdown("**DS Data** (Required)")
        st.caption("Columns: WAFER_ID, DSENDDATE, DS_X, DS_Y, CATE1, CATE2")
        ds_file = st.file_uploader("DS CSV", type=["csv"], key="ds_upload")
    with ucol2:
        st.markdown("**IQC Data** (Required)")
        st.caption("Columns: GLOBAL_X, GLOBAL_Y, OPE_NO, ARRAY_WAFER_ID, VAL")
        iqc_file = st.file_uploader("IQC CSV", type=["csv"], key="iqc_upload")
    with ucol3:
        st.markdown("**Wafer Bond Mapping** (Required)")
        st.caption("Columns: CMOS_WAFER_ID, ARRAY_WAFER_ID")
        bond_file = st.file_uploader("Wafer Bond CSV", type=["csv"], key="bond_upload")

    if ds_file:
        ds_raw = parse_uploaded_csv(ds_file, date_cols=["DSENDDATE"])
        st.success(f"DS: {len(ds_raw):,} rows, {ds_raw['WAFER_ID'].nunique()} wafers")
    if iqc_file:
        iqc_raw = parse_uploaded_csv(iqc_file)
        st.success(f"IQC: {len(iqc_raw):,} rows")
    if bond_file:
        bond_raw = parse_uploaded_csv(bond_file)
        st.success(f"Wafer Bond: {len(bond_raw):,} rows")

    st.divider()

# ---------------------------------------------------------------------------
# Execution
# ---------------------------------------------------------------------------

if not run_button:
    st.info("Set parameters in the sidebar and click **Run Optimization**.")
    st.stop()

if not failure_category.strip():
    st.error("Failure category is required.")
    st.stop()

if start_date > end_date:
    st.error("Start date must be before end date.")
    st.stop()

# Load data based on source
if data_source == "Demo (built-in sample data)":
    ds_raw = load_demo_ds()
    iqc_raw = load_demo_iqc()
    bond_raw = load_demo_bond()
else:
    if ds_raw is None or iqc_raw is None or bond_raw is None:
        st.error("Please upload all 3 CSV files: DS data, IQC data, and Wafer Bond mapping.")
        st.stop()
    required_ds = ["WAFER_ID", "DS_X", "DS_Y", "CATE1", "CATE2"]
    missing_ds = [c for c in required_ds if c not in ds_raw.columns]
    if missing_ds:
        st.error(f"DS CSV is missing columns: {missing_ds}")
        st.stop()
    required_iqc = ["GLOBAL_X", "GLOBAL_Y", "ARRAY_WAFER_ID", "VAL"]
    missing_iqc = [c for c in required_iqc if c not in iqc_raw.columns]
    if missing_iqc:
        st.error(f"IQC CSV is missing columns: {missing_iqc}")
        st.stop()
    required_bond = ["CMOS_WAFER_ID", "ARRAY_WAFER_ID"]
    missing_bond = [c for c in required_bond if c not in bond_raw.columns]
    if missing_bond:
        st.error(f"Wafer Bond CSV is missing columns: {missing_bond}")
        st.stop()

coord = load_coord_mapping()

progress = st.progress(0, text="Starting analysis...")

# Step 1: Period filter
ds = filter_ds_by_period(ds_raw, start_date, end_date)
if ds.empty:
    st.error(f"No DS data found for period {start_date} ~ {end_date}.")
    st.stop()
progress.progress(15, text=f"[1/7] DS filtered: {len(ds):,} rows, {ds['WAFER_ID'].nunique()} wafers")

# Step 2: IQC filter
iqc = iqc_raw.copy()
if iqc_ope_no.strip():
    iqc = iqc[iqc["OPE_NO"] == iqc_ope_no.strip()]
    if iqc.empty:
        st.error(f"No IQC data found for ope_no = {iqc_ope_no}")
        st.stop()
progress.progress(25, text=f"[2/7] IQC: {len(iqc):,} rows")

# Step 3: Align
try:
    aligned = align_data(ds, iqc, bond_raw, coord)
except Exception as e:
    st.error(f"Alignment failed: {e}")
    st.stop()

measured_count = (aligned["measurement_status"] == "measured").sum()
unmeasured_count = (aligned["measurement_status"] == "not_measured").sum()

if aligned.empty:
    st.error("No aligned data. Check that DS WAFER_IDs match CMOS_WAFER_ID in the wafer bond mapping.")
    st.stop()
progress.progress(45, text=f"[3/7] Aligned: {len(aligned):,} rows (measured: {measured_count:,})")

# Step 4: Correlation
cat_col = category_column.upper()
corr_pb, p_pb, corr_sp, p_sp = compute_correlation(aligned, failure_category, cat_col)
progress.progress(60, text="[4/7] Correlation analysis complete")

# Step 5: Position stats
pos_stats = compute_position_stats(aligned, failure_category, cat_col)
progress.progress(72, text="[5/7] Position statistics computed")

# Step 6: Recommendations
recommendations = score_and_rank(pos_stats, coord, top_n)
progress.progress(88, text=f"[6/7] {len(recommendations)} coordinates recommended")

# Step 7: Visualization
fig = make_wafer_map(pos_stats, recommendations, failure_category, corr_pb)
progress.progress(100, text="[7/7] Complete")

# ---------------------------------------------------------------------------
# Display results
# ---------------------------------------------------------------------------

st.divider()

col1, col2, col3, col4 = st.columns(4)
col1.metric("DS Rows", f"{len(ds):,}")
col2.metric("Aligned Rows", f"{len(aligned):,}")
col3.metric("Measured", f"{measured_count:,}")
col4.metric("Unmeasured", f"{unmeasured_count:,}")

st.subheader("Correlation Analysis")
if corr_pb is not None:
    c1, c2 = st.columns(2)
    c1.metric("Point-biserial r", f"{corr_pb:.4f}", delta=f"p={p_pb:.2e}")
    c2.metric("Spearman rho", f"{corr_sp:.4f}", delta=f"p={p_sp:.2e}")
else:
    st.warning("Insufficient measured data for correlation analysis.")

st.subheader("Recommended Measurement Coordinates")
if recommendations.empty:
    st.warning("No candidate coordinates found. Try adjusting parameters.")
else:
    st.dataframe(
        recommendations.style.format({
            "target_rate": "{:.1%}",
            "priority_score": "{:.3f}",
            "hotspot_prox": "{:.3f}",
            "coverage_dist": "{:.1f}",
        }),
        use_container_width=True,
        hide_index=True,
    )
    csv = recommendations.to_csv(index=False)
    st.download_button(
        "Download CSV",
        csv,
        file_name="recommended_coordinates.csv",
        mime="text/csv",
    )

st.subheader("Wafer Map")
st.pyplot(fig)
plt.close(fig)
