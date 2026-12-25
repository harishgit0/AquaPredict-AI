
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

REPORT_DIR = PROJECT_ROOT / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_RUNS = (
    REPORT_DIR / "persistent_high_value_runs_v3.csv"
)

OUTPUT_READINGS = (
    REPORT_DIR / "persistent_high_value_run_readings_v3.csv"
)

THRESHOLD = 30

TARGET_WELLS = {
    "AJMER RURAL": [
        "AJM_26.469764_74.415755_PZ"
    ],
    "SILORA": [
        "AJM_26.748992_74.730448_DW",
        "AJM_26.715440_74.799890_DW"
    ]
}


# =========================================================
# HELPER
# =========================================================

def find_column(df, candidates, description):

    matches = [
        col for col in candidates
        if col in df.columns
    ]

    if len(matches) != 1:
        raise ValueError(
            f"Could not identify {description}.\n"
            f"Available columns: {df.columns.tolist()}"
        )

    return matches[0]


# =========================================================
# 1. LOAD CURATED SOURCE DATA
# =========================================================

if not SOURCE_FILE.exists():
    raise FileNotFoundError(SOURCE_FILE)

df = pd.read_csv(SOURCE_FILE)

date_col = find_column(
    df,
    ["Date", "Observation_Date", "Water_Level_Date"],
    "observation date"
)

well_col = find_column(
    df,
    ["Provisional_Well_ID", "Well_ID", "Well_ID_Provisional"],
    "well ID"
)

block_col = find_column(
    df,
    ["Block", "Block_Name"],
    "block"
)

actual_col = find_column(
    df,
    ["Water Level", "Water_Level", "Groundwater_Level"],
    "actual water level"
)

df = df[
    [date_col, well_col, block_col, actual_col]
].copy()

df.columns = [
    "Observation_Date",
    "Well_ID",
    "Block",
    "Actual"
]

df["Observation_Date"] = pd.to_datetime(
    df["Observation_Date"],
    errors="coerce"
)

df["Actual"] = pd.to_numeric(
    df["Actual"],
    errors="coerce"
)

df["Well_ID"] = (
    df["Well_ID"].astype(str).str.strip()
)

df["Block"] = (
    df["Block"].astype(str).str.strip().str.upper()
)

df = df.dropna(
    subset=["Observation_Date", "Actual"]
)

df = df[
    (df["Well_ID"] != "") &
    (df["Well_ID"].str.lower() != "nan")
].copy()


# =========================================================
# 2. FILTER THE THREE TARGET WELLS
# =========================================================

selected_parts = []

for block, well_ids in TARGET_WELLS.items():

    part = df[
        (df["Block"] == block) &
        (df["Well_ID"].isin(well_ids))
    ].copy()

    selected_parts.append(part)

selected = pd.concat(
    selected_parts,
    ignore_index=True
)

if selected.empty:
    raise ValueError(
        "No observations found for the selected wells."
    )

# Verify one measurement per well per date.
duplicates = selected.duplicated(
    subset=["Block", "Well_ID", "Observation_Date"],
    keep=False
)

if duplicates.any():
    raise ValueError(
        "Duplicate well-date measurements found. "
        "Inspect the source before calculating runs."
    )

selected = selected.sort_values(
    ["Block", "Well_ID", "Observation_Date"]
).copy()


# =========================================================
# 3. IDENTIFY CONSECUTIVE HIGH-VALUE RUNS
# =========================================================

selected["Is_High_Value"] = (
    selected["Actual"] >= THRESHOLD
)

run_summaries = []
run_readings = []

for (block, well_id), group in selected.groupby(
    ["Block", "Well_ID"]
):

    group = group.sort_values(
        "Observation_Date"
    ).copy()

    # Every transition from low to high starts a new run.
    group["Run_Start"] = (
        group["Is_High_Value"] &
        ~group["Is_High_Value"].shift(
            fill_value=False
        )
    )

    group["Run_ID"] = (
        group["Run_Start"].cumsum()
    )

    high_rows = group[
        group["Is_High_Value"]
    ].copy()

    if high_rows.empty:
        continue

    for run_id, run in high_rows.groupby("Run_ID"):

        run = run.sort_values(
            "Observation_Date"
        ).copy()

        dates = run["Observation_Date"]

        gaps = dates.diff().dt.days.dropna()

        first_date = dates.iloc[0]
        last_date = dates.iloc[-1]

        elapsed_days = (
            last_date - first_date
        ).days

        run_number = int(run_id)

        run_key = (
            f"{block}_{well_id}_RUN_{run_number}"
        )

        run_summaries.append({
            "Block": block,
            "Well_ID": well_id,
            "Run_ID": run_number,
            "Run_Key": run_key,
            "First_Observation": first_date,
            "Last_Observation": last_date,
            "High_Value_Observations": len(run),
            "Elapsed_Days": elapsed_days,
            "Mean_Gap_Days": (
                round(gaps.mean(), 1)
                if not gaps.empty else 0
            ),
            "Maximum_Gap_Days": (
                int(gaps.max())
                if not gaps.empty else 0
            ),
            "Minimum_Actual": run["Actual"].min(),
            "Maximum_Actual": run["Actual"].max(),
            "Mean_Actual": run["Actual"].mean()
        })

        # Preserve every reading within this run.
        run["Run_ID"] = run_number
        run["Run_Key"] = run_key

        run["Days_Since_Previous_Observation"] = (
            run["Observation_Date"]
            .diff()
            .dt.days
        )

        run_readings.append(
            run[
                [
                    "Block",
                    "Well_ID",
                    "Run_ID",
                    "Run_Key",
                    "Observation_Date",
                    "Actual",
                    "Days_Since_Previous_Observation"
                ]
            ]
        )


# =========================================================
# 4. BUILD RESULT DATAFRAMES
# =========================================================

if not run_summaries:
    raise ValueError(
        "No high-value runs found for the selected wells."
    )

runs_df = pd.DataFrame(run_summaries)

readings_df = pd.concat(
    run_readings,
    ignore_index=True
)

runs_df = runs_df.sort_values(
    ["Block", "Well_ID", "First_Observation"]
)

readings_df = readings_df.sort_values(
    ["Block", "Well_ID", "Run_ID", "Observation_Date"]
)


# =========================================================
# 5. SAVE COMPLETE RESULTS
# =========================================================

runs_df.to_csv(
    OUTPUT_RUNS,
    index=False,
    date_format="%Y-%m-%d",
    float_format="%.2f"
)

readings_df.to_csv(
    OUTPUT_READINGS,
    index=False,
    date_format="%Y-%m-%d",
    float_format="%.2f"
)


# =========================================================
# 6. COMPACT TERMINAL SUMMARY
# =========================================================

print("\n" + "=" * 85)
print("PERSISTENT HIGH-VALUE OBSERVATION RUNS")
print("=" * 85)

display = runs_df[
    [
        "Block",
        "Well_ID",
        "Run_ID",
        "First_Observation",
        "Last_Observation",
        "High_Value_Observations",
        "Elapsed_Days",
        "Maximum_Gap_Days",
        "Minimum_Actual",
        "Maximum_Actual"
    ]
].copy()

display.columns = [
    "Block",
    "Well_ID",
    "Run",
    "Start",
    "End",
    "Count",
    "Days",
    "Max_Gap",
    "Min",
    "Max"
]

display["Start"] = (
    display["Start"].dt.strftime("%Y-%m-%d")
)

display["End"] = (
    display["End"].dt.strftime("%Y-%m-%d")
)

print(display.to_string(index=False))

print("\n" + "=" * 85)
print("ANALYSIS COMPLETED")
print("=" * 85)

print(f"High-value runs: {len(runs_df)}")
print(f"Readings inside runs: {len(readings_df)}")
print(f"Run summary: {OUTPUT_RUNS}")
print(f"Individual readings: {OUTPUT_READINGS}")
