
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "reports/h2_intermediate_change_diagnostics_v3.csv"
REPORT_DIR = ROOT / "reports"

df = pd.read_csv(INPUT)

# Keep only cases where the measurement decreased and then increased.
df = df[
    (df["Origin_to_Intermediate_Change"] < 0)
    & (df["Intermediate_to_Target_Change"] > 0)
].copy()

if df.empty:
    raise ValueError("No Down-to-Up cases found.")

# Rebound magnitude: intermediate measurement to target measurement.
df["Rebound_Magnitude"] = (
    df["Intermediate_to_Target_Change"]
)

df["Rebound_Group"] = pd.cut(
    df["Rebound_Magnitude"],
    bins=[0, 1, 3, 5, np.inf],
    labels=["<=1", "1-3", "3-5", ">5"],
    include_lowest=True,
)

df["XGBoost_Win"] = (
    df["XGBoost_Absolute_Error"]
    < df["Persistence_Absolute_Error"]
)

# ---------------------------------------------------------
# 1. BLOCK-LEVEL ANALYSIS
# ---------------------------------------------------------

block_summary = (
    df.groupby("Block")
    .agg(
        Samples=("Target_Value", "size"),
        Wells=("Provisional_Well_ID", "nunique"),
        Mean_Rebound=("Rebound_Magnitude", "mean"),
        Median_Rebound=("Rebound_Magnitude", "median"),
        XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
        Persistence_MAE=("Persistence_Absolute_Error", "mean"),
        XGBoost_Bias=("XGBoost_Bias", "mean"),
        XGBoost_Win_Rate=("XGBoost_Win", "mean"),
    )
    .reset_index()
)

block_summary["XGBoost_Improvement_Percent"] = (
    (
        block_summary["Persistence_MAE"]
        - block_summary["XGBoost_MAE"]
    )
    / block_summary["Persistence_MAE"].replace(0, np.nan)
    * 100
)

block_summary["XGBoost_Win_Rate"] *= 100

block_summary = block_summary.sort_values(
    "Samples", ascending=False
)

# ---------------------------------------------------------
# 2. WELL-LEVEL ANALYSIS
# ---------------------------------------------------------

well_summary = (
    df.groupby(["Block", "Provisional_Well_ID"])
    .agg(
        Samples=("Target_Value", "size"),
        Mean_Rebound=("Rebound_Magnitude", "mean"),
        Maximum_Rebound=("Rebound_Magnitude", "max"),
        XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
        Persistence_MAE=("Persistence_Absolute_Error", "mean"),
        XGBoost_Bias=("XGBoost_Bias", "mean"),
        XGBoost_Win_Rate=("XGBoost_Win", "mean"),
    )
    .reset_index()
)

well_summary["XGBoost_Improvement_Percent"] = (
    (
        well_summary["Persistence_MAE"]
        - well_summary["XGBoost_MAE"]
    )
    / well_summary["Persistence_MAE"].replace(0, np.nan)
    * 100
)

well_summary["XGBoost_Win_Rate"] *= 100

well_summary = well_summary.sort_values(
    ["Samples", "XGBoost_MAE"],
    ascending=[False, False],
)

# ---------------------------------------------------------
# 3. REBOUND-MAGNITUDE ANALYSIS
# ---------------------------------------------------------

rebound_summary = (
    df.groupby("Rebound_Group", observed=False)
    .agg(
        Samples=("Target_Value", "size"),
        Mean_Rebound=("Rebound_Magnitude", "mean"),
        XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
        Persistence_MAE=("Persistence_Absolute_Error", "mean"),
        XGBoost_Bias=("XGBoost_Bias", "mean"),
        XGBoost_Win_Rate=("XGBoost_Win", "mean"),
    )
    .reset_index()
)

rebound_summary["XGBoost_Improvement_Percent"] = (
    (
        rebound_summary["Persistence_MAE"]
        - rebound_summary["XGBoost_MAE"]
    )
    / rebound_summary["Persistence_MAE"].replace(0, np.nan)
    * 100
)

rebound_summary["XGBoost_Win_Rate"] *= 100

# ---------------------------------------------------------
# 4. SAVE REPORTS
# ---------------------------------------------------------

REPORT_DIR.mkdir(parents=True, exist_ok=True)

df.to_csv(
    REPORT_DIR / "h2_down_to_up_cases_v3.csv",
    index=False,
)

block_summary.to_csv(
    REPORT_DIR / "h2_down_to_up_block_summary_v3.csv",
    index=False,
)

well_summary.to_csv(
    REPORT_DIR / "h2_down_to_up_well_summary_v3.csv",
    index=False,
)

rebound_summary.to_csv(
    REPORT_DIR / "h2_down_to_up_rebound_summary_v3.csv",
    index=False,
)

# ---------------------------------------------------------
# 5. CONCISE TERMINAL OUTPUT
# ---------------------------------------------------------

print("=" * 75)
print("H2 DOWN-TO-UP ERROR CONCENTRATION ANALYSIS")
print("=" * 75)

print(f"Total cases: {len(df)}")
print(f"Unique blocks: {df['Block'].nunique()}")
print(f"Unique provisional wells: {df['Provisional_Well_ID'].nunique()}")

print("\nBLOCK-LEVEL RESULTS")
print(
    block_summary.round(3).to_string(index=False)
)

print("\nTOP 10 WELLS BY CASE COUNT")
print(
    well_summary.head(10).round(3).to_string(index=False)
)

print("\nREBOUND-MAGNITUDE RESULTS")
print(
    rebound_summary.round(3).to_string(index=False)
)

print("\nREPORTS SAVED:")
print("reports/h2_down_to_up_cases_v3.csv")
print("reports/h2_down_to_up_block_summary_v3.csv")
print("reports/h2_down_to_up_well_summary_v3.csv")
print("reports/h2_down_to_up_rebound_summary_v3.csv")
