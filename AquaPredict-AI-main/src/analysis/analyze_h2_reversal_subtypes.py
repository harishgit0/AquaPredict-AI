
from pathlib import Path
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]

INPUT = ROOT / "reports/h2_intermediate_change_diagnostics_v3.csv"
REPORT = ROOT / "reports/h2_reversal_subtype_summary_v3.csv"

df = pd.read_csv(INPUT)

first = df["Origin_to_Intermediate_Change"]
second = df["Intermediate_to_Target_Change"]

conditions = [
    (first < 0) & (second > 0),
    (first > 0) & (second < 0),
    (first > 0) & (second > 0),
    (first < 0) & (second < 0),
]

labels = [
    "DOWN_TO_UP",
    "UP_TO_DOWN",
    "UP_TO_UP",
    "DOWN_TO_DOWN",
]

df["Change_Pattern"] = np.select(
    conditions,
    labels,
    default="FLAT_OR_UNCLEAR",
)

summary = (
    df.groupby("Change_Pattern")
    .agg(
        Samples=("Target_Value", "size"),
        Mean_First_Change=(
            "Origin_to_Intermediate_Change", "mean"
        ),
        Mean_Second_Change=(
            "Intermediate_to_Target_Change", "mean"
        ),
        XGBoost_MAE=("XGBoost_Absolute_Error", "mean"),
        Persistence_MAE=("Persistence_Absolute_Error", "mean"),
        XGBoost_Bias=("XGBoost_Bias", "mean"),
        Persistence_Bias=("Persistence_Bias", "mean"),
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

summary["XGBoost_Win_Rate_Percent"] = (
    df.groupby("Change_Pattern")
    .apply(
        lambda g: (
            g["XGBoost_Absolute_Error"]
            < g["Persistence_Absolute_Error"]
        ).mean() * 100,
        include_groups=False,
    )
    .values
)

summary = summary.sort_values(
    "Samples", ascending=False
)

summary.to_csv(REPORT, index=False)

print("=" * 75)
print("H2 REVERSAL SUBTYPE ANALYSIS")
print("=" * 75)
print(summary.round(3).to_string(index=False))

print("\nTotal predictions:", len(df))
print("Report saved:", REPORT.relative_to(ROOT))
