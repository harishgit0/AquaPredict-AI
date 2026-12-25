
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "reports/h2_intermediate_change_diagnostics_v3.csv"
REPORT_DIR = ROOT / "reports"

df = pd.read_csv(INPUT)

# Down -> Up cases only.
df = df[
    (df["Origin_to_Intermediate_Change"] < 0)
    & (df["Intermediate_to_Target_Change"] > 0)
].copy()

if df.empty:
    raise ValueError("No Down-to-Up cases found.")

# Convert initial decrease into a positive magnitude.
df["Initial_Drop"] = -df["Origin_to_Intermediate_Change"]
df["Rebound"] = df["Intermediate_to_Target_Change"]

# Two-dimensional magnitude groups.
bins = [0, 1, 3, 5, 10, np.inf]
labels = ["<=1", "1-3", "3-5", "5-10", ">10"]

df["Drop_Group"] = pd.cut(
    df["Initial_Drop"],
    bins=bins,
    labels=labels,
    include_lowest=True,
)

df["Rebound_Group"] = pd.cut(
    df["Rebound"],
    bins=bins,
    labels=labels,
    include_lowest=True,
)

df["XGBoost_Win"] = (
    df["XGBoost_Absolute_Error"]
    < df["Persistence_Absolute_Error"]
)

# --------------------------------------------------
# 1. TWO-DIMENSIONAL ERROR ANALYSIS
# --------------------------------------------------

summary = (
    df.groupby(
        ["Drop_Group", "Rebound_Group"],
        observed=False
    )
    .agg(
        Samples=("Target_Value", "size"),
        Mean_Initial_Drop=("Initial_Drop", "mean"),
        Mean_Rebound=("Rebound", "mean"),
        XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
        Persistence_MAE=("Persistence_Absolute_Error", "mean"),
        XGBoost_Bias=("XGBoost_Bias", "mean"),
        XGBoost_Win_Rate=("XGBoost_Win", "mean"),
    )
    .reset_index()
)

summary["XGBoost_Improvement_Percent"] = (
    (
        summary["Persistence_MAE"] - summary["XGBoost_MAE"]
    )
    / summary["Persistence_MAE"].replace(0, np.nan)
    * 100
)

summary["XGBoost_Win_Rate"] *= 100

# Retain populated combinations for concise terminal output.
populated = summary[summary["Samples"] > 0].copy()

# --------------------------------------------------
# 2. INITIAL DROP ONLY
# --------------------------------------------------

drop_summary = (
    df.groupby("Drop_Group", observed=False)
    .agg(
        Samples=("Target_Value", "size"),
        Mean_Drop=("Initial_Drop", "mean"),
        Mean_Rebound=("Rebound", "mean"),
        XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
        Persistence_MAE=("Persistence_Absolute_Error", "mean"),
        XGBoost_Bias=("XGBoost_Bias", "mean"),
        XGBoost_Win_Rate=("XGBoost_Win", "mean"),
    )
    .reset_index()
)

drop_summary["XGBoost_Improvement_Percent"] = (
    (
        drop_summary["Persistence_MAE"] - drop_summary["XGBoost_MAE"]
    )
    / drop_summary["Persistence_MAE"].replace(0, np.nan)
    * 100
)
drop_summary["XGBoost_Win_Rate"] *= 100

# --------------------------------------------------
# 3. REBOUND ONLY
# --------------------------------------------------

rebound_summary = (
    df.groupby("Rebound_Group", observed=False)
    .agg(
        Samples=("Target_Value", "size"),
        Mean_Drop=("Initial_Drop", "mean"),
        Mean_Rebound=("Rebound", "mean"),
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

# --------------------------------------------------
# 4. SAVE REPORTS
# --------------------------------------------------

REPORT_DIR.mkdir(parents=True, exist_ok=True)

summary.to_csv(
    REPORT_DIR / "h2_reversal_2d_summary_v3.csv",
    index=False,
)

drop_summary.to_csv(
    REPORT_DIR / "h2_reversal_initial_drop_summary_v3.csv",
    index=False,
)

rebound_summary.to_csv(
    REPORT_DIR / "h2_reversal_rebound_summary_v3.csv",
    index=False,
)

# --------------------------------------------------
# 5. TERMINAL OUTPUT
# --------------------------------------------------

print("=" * 78)
print("H2 REVERSAL: TWO-DIMENSIONAL ERROR ANALYSIS")
print("=" * 78)

print(f"Total Down-to-Up cases: {len(df)}")
print(f"Initial drop range: {df['Initial_Drop'].min():.2f} to {df['Initial_Drop'].max():.2f}")
print(f"Rebound range: {df['Rebound'].min():.2f} to {df['Rebound'].max():.2f}")

print("\n1. INITIAL DROP × REBOUND COMBINATIONS")
print(
    populated.round(3).to_string(index=False)
)

print("\n2. ERROR BY INITIAL DROP")
print(
    drop_summary.round(3).to_string(index=False)
)

print("\n3. ERROR BY REBOUND")
print(
    rebound_summary.round(3).to_string(index=False)
)

print("\nReports saved:")
print("reports/h2_reversal_2d_summary_v3.csv")
print("reports/h2_reversal_initial_drop_summary_v3.csv")
print("reports/h2_reversal_rebound_summary_v3.csv")
