
import pandas as pd
from pathlib import Path

# =========================================================
# CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SOURCE_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "ajmer_monthly_curated_v3.csv"
)

CONTRIBUTOR_FILE = (
    PROJECT_ROOT
    / "reports"
    / "high_value_well_concentration_v3.csv"
)

REPORT_DIR = PROJECT_ROOT / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_HISTORY = (
    REPORT_DIR / "top_well_chronological_history_v3.csv"
)

OUTPUT_SUMMARY = (
    REPORT_DIR / "top_well_chronological_summary_v3.csv"
)

TOP_N = 3
HIGH_VALUE_THRESHOLD = 30

SELECTED_BLOCKS = [
    "AJMER RURAL",
    "PEESANGAN",
    "SILORA",
    "MASUDA"
]


# =========================================================
# HELPER FUNCTION
# =========================================================

def find_column(df, candidates, description, file_path):

    matches = [
        col for col in candidates
        if col in df.columns
    ]

    if len(matches) != 1:
        raise ValueError(
            f"Could not identify {description} in {file_path}.\n"
            f"Available columns: {df.columns.tolist()}"
        )

    return matches[0]


# =========================================================
# 1. LOAD HIGH-VALUE WELL CONTRIBUTION REPORT
# =========================================================

contributors = pd.read_csv(CONTRIBUTOR_FILE)

required_columns = [
    "Horizon",
    "Block",
    "Well_ID",
    "High_Value_Samples"
]

missing = [
    col for col in required_columns
    if col not in contributors.columns
]

if missing:
    raise ValueError(
        f"Missing contributor report columns: {missing}"
    )

contributors["Block"] = (
    contributors["Block"]
    .astype(str)
    .str.strip()
    .str.upper()
)

contributors["Well_ID"] = (
    contributors["Well_ID"]
    .astype(str)
    .str.strip()
)

contributors["High_Value_Samples"] = pd.to_numeric(
    contributors["High_Value_Samples"],
    errors="coerce"
)

contributors = contributors[
    contributors["Block"].isin(SELECTED_BLOCKS)
].copy()


# Select top 3 wells independently for each horizon and block.
top_wells = (
    contributors
    .sort_values(
        [
            "Horizon",
            "Block",
            "High_Value_Samples",
            "Well_ID"
        ],
        ascending=[True, True, False, True]
    )
    .groupby(
        ["Horizon", "Block"],
        group_keys=False
    )
    .head(TOP_N)
    .copy()
)

top_wells = top_wells[required_columns].copy()


# =========================================================
# 2. LOAD ORIGINAL CURATED MEASUREMENT DATA
# =========================================================

source = pd.read_csv(SOURCE_FILE)

date_col = find_column(
    source,
    [
        "Date",
        "Observation_Date",
        "Water_Level_Date"
    ],
    "observation date",
    SOURCE_FILE
)

well_col = find_column(
    source,
    [
        "Provisional_Well_ID",
        "Well_ID",
        "Well_ID_Provisional"
    ],
    "well ID",
    SOURCE_FILE
)

block_col = find_column(
    source,
    [
        "Block",
        "Block_Name"
    ],
    "block",
    SOURCE_FILE
)

actual_col = find_column(
    source,
    [
        "Water Level",
        "Water_Level",
        "Groundwater_Level"
    ],
    "actual measurement",
    SOURCE_FILE
)

history = source[
    [
        date_col,
        well_col,
        block_col,
        actual_col
    ]
].copy()

history.columns = [
    "Observation_Date",
    "Well_ID",
    "Block",
    "Actual"
]

history["Observation_Date"] = pd.to_datetime(
    history["Observation_Date"],
    errors="coerce"
)

history["Actual"] = pd.to_numeric(
    history["Actual"],
    errors="coerce"
)

history["Well_ID"] = (
    history["Well_ID"]
    .astype(str)
    .str.strip()
)

history["Block"] = (
    history["Block"]
    .astype(str)
    .str.strip()
    .str.upper()
)

history = history.dropna(
    subset=[
        "Observation_Date",
        "Actual"
    ]
)

history = history[
    (history["Well_ID"] != "") &
    (history["Well_ID"].str.lower() != "nan")
].copy()


# =========================================================
# 3. EXTRACT FULL HISTORY OF SELECTED WELLS
# =========================================================

selected_history = top_wells.merge(
    history,
    on=[
        "Block",
        "Well_ID"
    ],
    how="left"
)

selected_history = selected_history.dropna(
    subset=[
        "Observation_Date",
        "Actual"
    ]
)

selected_history = selected_history.sort_values(
    [
        "Horizon",
        "Block",
        "Well_ID",
        "Observation_Date"
    ]
).copy()

if selected_history.empty:
    raise ValueError(
        "No measurement history matched the selected wells. "
        "Check the well IDs and block labels."
    )


# =========================================================
# 4. CALCULATE CONSECUTIVE HIGH-VALUE OBSERVATIONS
# =========================================================

selected_history["Is_High_Value"] = (
    selected_history["Actual"] >= HIGH_VALUE_THRESHOLD
)

selected_history["Consecutive_High_Value_Count"] = (
    selected_history
    .groupby(
        [
            "Horizon",
            "Block",
            "Well_ID"
        ]
    )["Is_High_Value"]
    .transform(
        lambda values: (
            values.groupby(
                (~values).cumsum()
            ).cumsum()
        )
    )
    .astype(int)
)


# =========================================================
# 5. BUILD WELL-LEVEL SUMMARY
# =========================================================

summary = (
    selected_history
    .groupby(
        [
            "Horizon",
            "Block",
            "Well_ID"
        ]
    )
    .agg(
        Total_Observations=(
            "Actual",
            "size"
        ),
        High_Value_Observations=(
            "Is_High_Value",
            "sum"
        ),
        First_Observation=(
            "Observation_Date",
            "min"
        ),
        Last_Observation=(
            "Observation_Date",
            "max"
        ),
        Maximum_Actual=(
            "Actual",
            "max"
        ),
        Mean_Actual=(
            "Actual",
            "mean"
        ),
        Maximum_Consecutive_High=(
            "Consecutive_High_Value_Count",
            "max"
        )
    )
    .reset_index()
)

summary["High_Value_Observations"] = (
    summary["High_Value_Observations"].astype(int)
)

summary = summary.merge(
    top_wells[
        [
            "Horizon",
            "Block",
            "Well_ID",
            "High_Value_Samples"
        ]
    ],
    on=[
        "Horizon",
        "Block",
        "Well_ID"
    ],
    how="left",
    validate="one_to_one"
)

summary = summary.sort_values(
    [
        "Horizon",
        "Block",
        "High_Value_Samples"
    ],
    ascending=[True, True, False]
)


# =========================================================
# 6. SAVE COMPLETE CHRONOLOGICAL HISTORY
# =========================================================

selected_history = selected_history[
    [
        "Horizon",
        "Block",
        "Well_ID",
        "Observation_Date",
        "Actual",
        "Is_High_Value",
        "Consecutive_High_Value_Count"
    ]
].copy()

selected_history.to_csv(
    OUTPUT_HISTORY,
    index=False,
    date_format="%Y-%m-%d",
    float_format="%.2f"
)


# =========================================================
# 7. SAVE WELL-LEVEL SUMMARY
# =========================================================

summary.to_csv(
    OUTPUT_SUMMARY,
    index=False,
    date_format="%Y-%m-%d",
    float_format="%.2f"
)


# =========================================================
# 8. COMPACT TERMINAL OUTPUT
# =========================================================

print("\n" + "=" * 75)
print("TOP WELL CHRONOLOGICAL HISTORY - COMPACT SUMMARY")
print("=" * 75)

display = summary[
    [
        "Horizon",
        "Block",
        "Well_ID",
        "Total_Observations",
        "High_Value_Observations",
        "Maximum_Consecutive_High"
    ]
].copy()

display.columns = [
    "H",
    "Block",
    "Well_ID",
    "Total",
    "High",
    "Max_Streak"
]

print(display.to_string(index=False))

print("\n" + "=" * 75)
print("ANALYSIS COMPLETED")
print("=" * 75)

print(
    f"Well-horizon combinations: {len(summary)}"
)

print(
    f"Chronological observations: {len(selected_history)}"
)

print(f"Full history: {OUTPUT_HISTORY}")
print(f"Well summary: {OUTPUT_SUMMARY}")
