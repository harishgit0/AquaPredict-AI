
from pathlib import Path

import numpy as np
import pandas as pd


# =========================================================
# 1. PROJECT PATHS - V3 EXPERIMENT
# =========================================================

# File location:
# AquaPredict_AI/src/data/build_temporal_features.py
#
# parents[0] = src/data
# parents[1] = src
# parents[2] = AquaPredict_AI (project root)

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_DIR = PROJECT_ROOT / "reports"

INPUT_FILE = DATA_DIR / "ajmer_monthly_curated_v3.csv"

FEATURE_FILE = DATA_DIR / "ajmer_temporal_features_v3.csv"

AUDIT_FILE = REPORT_DIR / "temporal_feature_audit_v3.txt"


# =========================================================
# 2. CONFIGURATION
# =========================================================

HORIZONS = [1, 2]

MINIMUM_HISTORY = 2

WELL_ID_COLUMN = "Provisional_Well_ID"
DATE_COLUMN = "Date"
TARGET_COLUMN = "Water Level"


# =========================================================
# 3. LOAD AND VALIDATE DATA
# =========================================================

print("\nAQUAPREDICT AI - TEMPORAL FEATURE ENGINEERING V3")
print("=" * 60)

print("Project root:", PROJECT_ROOT)
print("Input file:", INPUT_FILE)

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"\nInput dataset not found:\n{INPUT_FILE}\n"
        "Check that ajmer_monthly_curated_v3.csv exists "
        "inside data/processed."
    )

df = pd.read_csv(
    INPUT_FILE,
    low_memory=False
)

required_columns = [
    WELL_ID_COLUMN,
    DATE_COLUMN,
    TARGET_COLUMN,
    "Type of Well",
    "Village",
    "Block",
    "Hyd_Formation",
    "Latitude",
    "Longitude",
]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )

df[DATE_COLUMN] = pd.to_datetime(
    df[DATE_COLUMN],
    errors="coerce"
)

df[TARGET_COLUMN] = pd.to_numeric(
    df[TARGET_COLUMN],
    errors="coerce"
)

for col in [
    "Latitude",
    "Longitude",
    "Depth_bgl",
    "RL (m)",
]:
    if col in df.columns:
        df[col] = pd.to_numeric(
            df[col],
            errors="coerce"
        )


# =========================================================
# 4. BASIC DATA QUALITY FILTERS
# =========================================================

total_records = len(df)

# Exclude records without a reliable provisional well ID,
# date, target value, or well type.

valid = df[
    df[WELL_ID_COLUMN].notna()
    & df[DATE_COLUMN].notna()
    & df[TARGET_COLUMN].notna()
    & df["Type of Well"].notna()
].copy()

valid = valid.sort_values(
    [WELL_ID_COLUMN, DATE_COLUMN]
).reset_index(drop=True)

duplicate_count = int(
    valid.duplicated(
        subset=[WELL_ID_COLUMN, DATE_COLUMN]
    ).sum()
)

if duplicate_count:
    raise ValueError(
        f"Found {duplicate_count} duplicate well-date records."
    )


# =========================================================
# 5. CREATE TEMPORAL FEATURES
# =========================================================

feature_rows = []

for well_id, group in valid.groupby(
    WELL_ID_COLUMN,
    sort=False
):

    group = group.sort_values(
        DATE_COLUMN
    ).reset_index(drop=True)

    levels = group[TARGET_COLUMN].to_numpy(
        dtype=float
    )

    dates = group[DATE_COLUMN].to_numpy()

    for origin_idx in range(
        MINIMUM_HISTORY - 1,
        len(group) - 1
    ):

        origin = group.iloc[origin_idx]

        # Historical measurements available at prediction time.
        history = levels[:origin_idx + 1]

        current_level = history[-1]

        previous_level = (
            history[-2]
            if len(history) >= 2
            else np.nan
        )

        lag_3 = (
            history[-3]
            if len(history) >= 3
            else np.nan
        )

        lag_4 = (
            history[-4]
            if len(history) >= 4
            else np.nan
        )

        # Interval between the two latest observations.
        previous_interval_days = (
            (
                pd.Timestamp(dates[origin_idx])
                - pd.Timestamp(dates[origin_idx - 1])
            ).days
            if origin_idx >= 1
            else np.nan
        )

        level_change = (
            current_level - previous_level
            if pd.notna(previous_level)
            else np.nan
        )

        level_rate = (
            level_change / previous_interval_days
            if (
                pd.notna(level_change)
                and previous_interval_days > 0
            )
            else np.nan
        )

        # Rolling features use historical observations only.
        rolling_3 = history[-3:]
        rolling_6 = history[-6:]

        rolling_mean_3 = float(
            np.mean(rolling_3)
        )

        rolling_mean_6 = float(
            np.mean(rolling_6)
        )

        rolling_std_3 = (
            float(np.std(rolling_3, ddof=1))
            if len(rolling_3) >= 2
            else np.nan
        )

        rolling_std_6 = (
            float(np.std(rolling_6, ddof=1))
            if len(rolling_6) >= 2
            else np.nan
        )

        origin_date = pd.Timestamp(
            dates[origin_idx]
        )

        month = origin_date.month

        # Cyclical representation of observation month.
        month_sin = np.sin(
            2 * np.pi * month / 12
        )

        month_cos = np.cos(
            2 * np.pi * month / 12
        )

        # -------------------------------------------------
        # FEATURE SNAPSHOT AT PREDICTION ORIGIN
        # -------------------------------------------------

        features = {
            "Provisional_Well_ID": well_id,

            "Origin_Date": origin_date,

            "Well_Type": origin["Type of Well"],

            "Village": origin["Village"],

            "Block": origin["Block"],

            "Hyd_Formation": origin["Hyd_Formation"],

            "Latitude": origin["Latitude"],

            "Longitude": origin["Longitude"],

            "Depth_bgl": origin.get(
                "Depth_bgl",
                np.nan
            ),

            "RL_m": origin.get(
                "RL (m)",
                np.nan
            ),

            "Water_Level_Lag_1": current_level,

            "Water_Level_Lag_2": previous_level,

            "Water_Level_Lag_3": lag_3,

            "Water_Level_Lag_4": lag_4,

            "Water_Level_Change_1": level_change,

            "Water_Level_Rate_Per_Day": level_rate,

            "Rolling_Mean_3": rolling_mean_3,

            "Rolling_Mean_6": rolling_mean_6,

            "Rolling_Std_3": rolling_std_3,

            "Rolling_Std_6": rolling_std_6,

            "Previous_Observation_Interval_Days":
                previous_interval_days,

            "Historical_Observation_Count":
                len(history),

            "Origin_Month": month,

            "Origin_Year": origin_date.year,

            "Origin_Month_Sin": month_sin,

            "Origin_Month_Cos": month_cos,
        }

        # -------------------------------------------------
        # CREATE NEXT-OBSERVATION TARGETS
        # -------------------------------------------------

        for horizon in HORIZONS:

            target_idx = origin_idx + horizon

            if target_idx >= len(group):
                continue

            target_date = pd.Timestamp(
                dates[target_idx]
            )

            target_level = levels[target_idx]

            row = features.copy()

            row["Horizon_Steps"] = horizon

            row["Horizon_Days"] = (
                target_date - origin_date
            ).days

            row["Target_Date"] = target_date

            row["Target_Water_Level"] = target_level

            feature_rows.append(row)


# =========================================================
# 6. BUILD FINAL FEATURE DATASET
# =========================================================

if not feature_rows:
    raise ValueError(
        "No temporal feature rows were generated. "
        "Check well histories and input data."
    )

features_df = pd.DataFrame(
    feature_rows
)

features_df = features_df.sort_values(
    [
        "Provisional_Well_ID",
        "Origin_Date",
        "Horizon_Steps",
    ]
).reset_index(drop=True)


# =========================================================
# 7. FEATURE DATA QUALITY CHECKS
# =========================================================

if features_df["Target_Water_Level"].isna().any():
    raise ValueError(
        "Missing target values found in feature dataset."
    )

if features_df["Horizon_Days"].le(0).any():
    raise ValueError(
        "Invalid forecasting horizon found."
    )

if features_df.duplicated(
    subset=[
        "Provisional_Well_ID",
        "Origin_Date",
        "Horizon_Steps",
    ]
).any():

    raise ValueError(
        "Duplicate well-origin-horizon rows found."
    )


# =========================================================
# 8. HORIZON AND BLOCK SUMMARIES
# =========================================================

horizon_summary = (
    features_df.groupby("Horizon_Steps")
    .agg(
        Samples=("Target_Water_Level", "size"),
        Unique_Wells=("Provisional_Well_ID", "nunique"),
        Mean_Horizon_Days=("Horizon_Days", "mean"),
        Min_Horizon_Days=("Horizon_Days", "min"),
        Max_Horizon_Days=("Horizon_Days", "max"),
    )
    .round(2)
)

block_summary = (
    features_df.groupby("Block")
    .agg(
        Samples=("Target_Water_Level", "size"),
        Unique_Wells=("Provisional_Well_ID", "nunique"),
    )
    .sort_values(
        "Samples",
        ascending=False
    )
)


# =========================================================
# 9. SAVE DATASET
# =========================================================

DATA_DIR.mkdir(
    parents=True,
    exist_ok=True
)

REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

features_df.to_csv(
    FEATURE_FILE,
    index=False
)


# =========================================================
# 10. CREATE AUDIT REPORT
# =========================================================

audit_lines = [
    "AQUAPREDICT AI - TEMPORAL FEATURE ENGINEERING V3",
    "=" * 60,
    f"Input dataset: {INPUT_FILE}",
    f"Original curated records: {total_records}",
    f"Records eligible for temporal processing: {len(valid)}",
    f"Excluded records: {total_records - len(valid)}",
    f"Unique provisional wells: {valid[WELL_ID_COLUMN].nunique()}",
    f"Duplicate well-date records: {duplicate_count}",
    "",
    "FEATURE DATASET",
    "-" * 40,
    f"Total feature rows: {len(features_df)}",
    f"Unique wells represented: {features_df['Provisional_Well_ID'].nunique()}",
    f"Feature columns: {len(features_df.columns)}",
    "",
    "HORIZON SUMMARY",
    "-" * 40,
    horizon_summary.to_string(),
    "",
    "BLOCK SUMMARY",
    "-" * 40,
    block_summary.to_string(),
    "",
    "TARGET INFORMATION",
    "-" * 40,
    "Target: Water Level",
    "Target unit: Not confirmed",
    "Horizon 1: Next available observation",
    "Horizon 2: Second next available observation",
    "No fixed monthly interval assumed.",
    "",
    "LEAKAGE PREVENTION",
    "-" * 40,
    "Historical features use observations up to Origin_Date only.",
    "Target_Date and Target_Water_Level are output labels.",
    "Future observations are not used to construct input features.",
    "Missing lag features are retained as NaN.",
    "No global imputation or normalization was performed.",
    "",
    "IDENTITY AND STANDARDIZATION NOTES",
    "-" * 40,
    "Provisional well IDs are inherited from the v3 curated dataset.",
    "Block labels use the v3 standardized block names.",
    "Unresolved well identities are excluded.",
    "Coordinate uniqueness is not assumed to prove station identity.",
    "",
    "OUTPUT FILE",
    str(FEATURE_FILE),
]

AUDIT_FILE.write_text(
    "\n".join(audit_lines),
    encoding="utf-8"
)


# =========================================================
# 11. TERMINAL SUMMARY
# =========================================================

print("\nDATA QUALITY SUMMARY")
print("-" * 40)

print("Original curated records:", total_records)
print("Eligible records:", len(valid))
print("Excluded records:", total_records - len(valid))
print("Unique provisional wells:", valid[WELL_ID_COLUMN].nunique())

print("\nFEATURE DATASET")
print("Total feature rows:", len(features_df))
print("Feature columns:", len(features_df.columns))
print(
    "Unique wells represented:",
    features_df["Provisional_Well_ID"].nunique()
)

print("\nHORIZON SUMMARY")
print(horizon_summary.to_string())

print("\nBLOCK SUMMARY")
print(block_summary.to_string())

print("\nFILES SAVED")
print(FEATURE_FILE)
print(AUDIT_FILE)

print("\nV3 FEATURE ENGINEERING FINISHED")
