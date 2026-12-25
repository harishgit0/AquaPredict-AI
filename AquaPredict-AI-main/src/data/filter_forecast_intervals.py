
from pathlib import Path
import pandas as pd


# =========================================================
# 1. PROJECT PATHS
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"
REPORT_DIR = PROJECT_ROOT / "reports"

INPUT_FILE = (
    DATA_DIR / "ajmer_temporal_features_v3.csv"
)

OUTPUT_FILE = (
    DATA_DIR / "ajmer_temporal_features_v3_filtered.csv"
)

AUDIT_FILE = (
    REPORT_DIR / "forecast_interval_filter_audit_v3.txt"
)


# =========================================================
# 2. FORECAST INTERVAL LIMITS
# =========================================================

MAX_INTERVAL_DAYS = {
    1: 250,
    2: 400,
}


# =========================================================
# 3. LOAD DATA
# =========================================================

if not INPUT_FILE.exists():
    raise FileNotFoundError(
        f"Input file not found: {INPUT_FILE}"
    )

df = pd.read_csv(
    INPUT_FILE,
    low_memory=False
)

required_columns = [
    "Horizon_Steps",
    "Horizon_Days",
    "Target_Water_Level",
    "Provisional_Well_ID",
    "Origin_Date",
    "Target_Date",
]

missing = [
    col for col in required_columns
    if col not in df.columns
]

if missing:
    raise ValueError(
        f"Missing columns: {missing}"
    )

df["Horizon_Steps"] = pd.to_numeric(
    df["Horizon_Steps"],
    errors="coerce"
)

df["Horizon_Days"] = pd.to_numeric(
    df["Horizon_Days"],
    errors="coerce"
)


# =========================================================
# 4. FILTER EACH FORECAST HORIZON
# =========================================================

filtered_parts = []
summary = []

for horizon, max_days in MAX_INTERVAL_DAYS.items():

    original = df[
        df["Horizon_Steps"] == horizon
    ].copy()

    filtered = original[
        original["Horizon_Days"].between(
            1,
            max_days
        )
    ].copy()

    excluded_count = (
        len(original) - len(filtered)
    )

    filtered_parts.append(filtered)

    summary.append({
        "Horizon_Steps": horizon,
        "Original_Samples": len(original),
        "Maximum_Allowed_Days": max_days,
        "Retained_Samples": len(filtered),
        "Excluded_Samples": excluded_count,
        "Retained_Wells": (
            filtered["Provisional_Well_ID"].nunique()
        ),
    })


# =========================================================
# 5. COMBINE FILTERED DATA
# =========================================================

if not filtered_parts:
    raise ValueError(
        "No forecast horizon data was found."
    )

result = pd.concat(
    filtered_parts,
    ignore_index=True
)

result = result.sort_values(
    [
        "Horizon_Steps",
        "Provisional_Well_ID",
        "Origin_Date",
    ]
).reset_index(drop=True)


# =========================================================
# 6. VALIDATE FILTERED DATA
# =========================================================

if result.empty:
    raise ValueError(
        "No samples remain after interval filtering."
    )

if result["Horizon_Days"].isna().any():
    raise ValueError(
        "Missing horizon intervals found."
    )

if result.duplicated(
    subset=[
        "Provisional_Well_ID",
        "Origin_Date",
        "Horizon_Steps",
    ]
).any():
    raise ValueError(
        "Duplicate forecasting samples found."
    )

for horizon, max_days in MAX_INTERVAL_DAYS.items():

    horizon_data = result[
        result["Horizon_Steps"] == horizon
    ]

    if not horizon_data.empty:
        assert horizon_data["Horizon_Days"].min() >= 1
        assert horizon_data["Horizon_Days"].max() <= max_days


# =========================================================
# 7. CREATE SUMMARY
# =========================================================

summary_df = pd.DataFrame(summary)

horizon_stats = (
    result.groupby("Horizon_Steps")
    .agg(
        Samples=("Target_Water_Level", "size"),
        Unique_Wells=("Provisional_Well_ID", "nunique"),
        Mean_Days=("Horizon_Days", "mean"),
        Median_Days=("Horizon_Days", "median"),
        Minimum_Days=("Horizon_Days", "min"),
        Maximum_Days=("Horizon_Days", "max"),
    )
    .round(2)
)


# =========================================================
# 8. SAVE OUTPUTS
# =========================================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

result.to_csv(
    OUTPUT_FILE,
    index=False
)


# =========================================================
# 9. WRITE AUDIT REPORT
# =========================================================

report = [
    "AQUAPREDICT AI - FORECAST INTERVAL FILTER AUDIT V3",
    "=" * 60,
    f"Input file: {INPUT_FILE}",
    f"Original feature samples: {len(df)}",
    f"Filtered feature samples: {len(result)}",
    f"Excluded feature samples: {len(df) - len(result)}",
    "",
    "FILTER RULES",
    "-" * 40,
    "Horizon 1: maximum 250 days",
    "Horizon 2: maximum 400 days",
    "",
    "HORIZON FILTER SUMMARY",
    "-" * 40,
    summary_df.to_string(index=False),
    "",
    "RETAINED HORIZON STATISTICS",
    "-" * 40,
    horizon_stats.to_string(),
    "",
    "IMPORTANT",
    "-" * 40,
    "Original observations have not been deleted.",
    "Only forecasting samples with excessive target intervals",
    "have been excluded from this filtered experiment.",
    "The thresholds reflect observed sampling cadence.",
    "They do not establish a confirmed measurement unit.",
    "",
    "OUTPUT FILE",
    str(OUTPUT_FILE),
]

AUDIT_FILE.write_text(
    "\n".join(report),
    encoding="utf-8"
)


# =========================================================
# 10. TERMINAL SUMMARY
# =========================================================

print("\nAQUAPREDICT AI - FORECAST INTERVAL FILTER V3")
print("=" * 50)

print("Original feature samples:", len(df))
print("Retained samples:", len(result))
print("Excluded samples:", len(df) - len(result))

print("\nFILTER SUMMARY")
print(summary_df.to_string(index=False))

print("\nRETAINED HORIZON STATISTICS")
print(horizon_stats.to_string())

print("\nFILES SAVED")
print(OUTPUT_FILE)
print(AUDIT_FILE)

print("\nINTERVAL FILTERING V3 FINISHED")
