
from pathlib import Path
import pandas as pd


# =========================================================
# 1. PROJECT PATHS AND CONFIGURATION
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"

INPUT_FILE = (
    DATA_DIR / "ajmer_temporal_features_v3_filtered.csv"
)

OUTPUT_DIR = DATA_DIR / "splits_v3"

REPORT_DIR = PROJECT_ROOT / "reports"

AUDIT_FILE = (
    REPORT_DIR / "temporal_split_audit_v3.txt"
)

TRAIN_RATIO = 0.70
VALIDATION_RATIO = 0.15

HORIZONS = [1, 2]


# =========================================================
# 2. LOAD DATA
# =========================================================

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Filtered v3 dataset not found: {INPUT_FILE}"
    )

df = pd.read_csv(
    INPUT_FILE,
    low_memory=False
)

required_columns = [
    "Provisional_Well_ID",
    "Origin_Date",
    "Target_Date",
    "Target_Water_Level",
    "Horizon_Steps",
    "Horizon_Days",
]

missing = [
    col for col in required_columns
    if col not in df.columns
]

if missing:
    raise ValueError(
        f"Missing required columns: {missing}"
    )

df["Origin_Date"] = pd.to_datetime(
    df["Origin_Date"],
    errors="coerce"
)

df["Target_Date"] = pd.to_datetime(
    df["Target_Date"],
    errors="coerce"
)

df["Horizon_Steps"] = pd.to_numeric(
    df["Horizon_Steps"],
    errors="coerce"
)

if df[required_columns].isna().any().any():
    raise ValueError(
        "Missing values found in required split columns."
    )

if not set(df["Horizon_Steps"].unique()).issubset(HORIZONS):
    raise ValueError(
        "Unexpected forecast horizon found."
    )

if df.duplicated(
    subset=[
        "Provisional_Well_ID",
        "Origin_Date",
        "Horizon_Steps",
    ]
).any():
    raise ValueError(
        "Duplicate well-origin-horizon samples found."
    )


# =========================================================
# 3. CHRONOLOGICAL SPLITTING FUNCTION
# =========================================================

def split_by_target_date(data):

    data = data.copy()

    unique_dates = sorted(
        data["Target_Date"].unique()
    )

    total_dates = len(unique_dates)

    if total_dates < 5:
        raise ValueError(
            f"Only {total_dates} unique target dates. "
            "Insufficient dates for a reliable three-way split."
        )

    train_end = int(
        total_dates * TRAIN_RATIO
    )

    validation_end = (
        train_end
        + int(total_dates * VALIDATION_RATIO)
    )

    train_dates = set(
        unique_dates[:train_end]
    )

    validation_dates = set(
        unique_dates[train_end:validation_end]
    )

    test_dates = set(
        unique_dates[validation_end:]
    )

    data["Split"] = "test"

    data.loc[
        data["Target_Date"].isin(train_dates),
        "Split"
    ] = "train"

    data.loc[
        data["Target_Date"].isin(validation_dates),
        "Split"
    ] = "validation"

    return data, {
        "total_dates": total_dates,
        "train_dates": train_dates,
        "validation_dates": validation_dates,
        "test_dates": test_dates,
    }


# =========================================================
# 4. PREPARE OUTPUT DIRECTORIES
# =========================================================

OUTPUT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

all_split_data = []

report_lines = [
    "AQUAPREDICT AI - CHRONOLOGICAL SPLIT AUDIT V3",
    "=" * 65,
    f"Input file: {INPUT_FILE}",
    "Split strategy: chronological by unique Target_Date",
    "Training ratio: 70%",
    "Validation ratio: 15%",
    "Testing ratio: remaining dates",
    "",
]


# =========================================================
# 5. SPLIT EACH HORIZON
# =========================================================

for horizon in HORIZONS:

    horizon_df = df[
        df["Horizon_Steps"] == horizon
    ].copy()

    if horizon_df.empty:
        raise ValueError(
            f"No samples found for horizon {horizon}."
        )

    split_df, date_groups = split_by_target_date(
        horizon_df
    )

    train = split_df[
        split_df["Split"] == "train"
    ].copy()

    validation = split_df[
        split_df["Split"] == "validation"
    ].copy()

    test = split_df[
        split_df["Split"] == "test"
    ].copy()

    if train.empty or validation.empty or test.empty:
        raise ValueError(
            f"An empty partition was created for horizon {horizon}."
        )

    # Validate chronological ordering.

    if not (
        train["Target_Date"].max()
        < validation["Target_Date"].min()
    ):
        raise ValueError(
            f"Training/validation date overlap for horizon {horizon}."
        )

    if not (
        validation["Target_Date"].max()
        < test["Target_Date"].min()
    ):
        raise ValueError(
            f"Validation/testing date overlap for horizon {horizon}."
        )

    # Validate that every sample belongs to exactly one split.

    if len(train) + len(validation) + len(test) != len(horizon_df):
        raise ValueError(
            f"Sample count mismatch for horizon {horizon}."
        )

    # -----------------------------------------------------
    # SAVE INDIVIDUAL PARTITIONS
    # -----------------------------------------------------

    train_file = (
        OUTPUT_DIR / f"horizon_{horizon}_train.csv"
    )

    validation_file = (
        OUTPUT_DIR / f"horizon_{horizon}_validation.csv"
    )

    test_file = (
        OUTPUT_DIR / f"horizon_{horizon}_test.csv"
    )

    train.to_csv(
        train_file,
        index=False
    )

    validation.to_csv(
        validation_file,
        index=False
    )

    test.to_csv(
        test_file,
        index=False
    )

    all_split_data.append(split_df)

    # -----------------------------------------------------
    # REPORT PARTITION DETAILS
    # -----------------------------------------------------

    report_lines.extend([
        "",
        "=" * 65,
        f"HORIZON {horizon}",
        "=" * 65,
        f"Unique target dates: {date_groups['total_dates']}",
        "",
        "TRAINING",
        f"Samples: {len(train)}",
        f"Wells: {train['Provisional_Well_ID'].nunique()}",
        f"Target date range: {train['Target_Date'].min().date()} "
        f"to {train['Target_Date'].max().date()}",
        "",
        "VALIDATION",
        f"Samples: {len(validation)}",
        f"Wells: {validation['Provisional_Well_ID'].nunique()}",
        f"Target date range: {validation['Target_Date'].min().date()} "
        f"to {validation['Target_Date'].max().date()}",
        "",
        "TESTING",
        f"Samples: {len(test)}",
        f"Wells: {test['Provisional_Well_ID'].nunique()}",
        f"Target date range: {test['Target_Date'].min().date()} "
        f"to {test['Target_Date'].max().date()}",
        "",
        "CHRONOLOGICAL VALIDATION: PASSED",
        (
            "Training max target date < validation min target date: "
            f"{train['Target_Date'].max() < validation['Target_Date'].min()}"
        ),
        (
            "Validation max target date < testing min target date: "
            f"{validation['Target_Date'].max() < test['Target_Date'].min()}"
        ),
    ])


# =========================================================
# 6. SAVE COMBINED SPLIT DATASET
# =========================================================

combined = pd.concat(
    all_split_data,
    ignore_index=True
)

combined_file = (
    OUTPUT_DIR / "all_horizons_temporal_splits.csv"
)

combined.to_csv(
    combined_file,
    index=False
)


# =========================================================
# 7. WRITE AUDIT REPORT
# =========================================================

report_lines.extend([
    "",
    "=" * 65,
    "OVERALL SUMMARY",
    "=" * 65,
    f"Total filtered samples: {len(df)}",
    f"Total split samples: {len(combined)}",
    f"Total unique wells: {combined['Provisional_Well_ID'].nunique()}",
    "",
    "Files saved:",
    str(combined_file),
    "",
    "IMPORTANT",
    "-" * 40,
    "Splitting is chronological by unique Target_Date.",
    "The same provisional well may occur across partitions.",
    "This evaluates later-period predictions for previously",
    "observed wells, not generalization to entirely unseen wells.",
    "V3 uses standardized historical block labels.",
    "Original block labels remain available in Block_Original.",
])

AUDIT_FILE.write_text(
    "\n".join(report_lines),
    encoding="utf-8"
)


# =========================================================
# 8. TERMINAL OUTPUT
# =========================================================

print("\nAQUAPREDICT AI - CHRONOLOGICAL DATA SPLITTING V3")
print("=" * 55)

for horizon in HORIZONS:

    part = combined[
        combined["Horizon_Steps"] == horizon
    ]

    print(f"\nHORIZON {horizon}")

    for split_name in [
        "train",
        "validation",
        "test",
    ]:

        subset = part[
            part["Split"] == split_name
        ]

        print(
            f"{split_name.capitalize():12s}: "
            f"{len(subset):5d} samples | "
            f"{subset['Provisional_Well_ID'].nunique():3d} wells | "
            f"{subset['Target_Date'].min().date()} "
            f"to {subset['Target_Date'].max().date()}"
        )

print("\nFILES SAVED")
print(OUTPUT_DIR)
print(AUDIT_FILE)

print("\nCHRONOLOGICAL SPLITTING V3 FINISHED")
