
from pathlib import Path
import pandas as pd


# =========================================================
# 1. PATHS
# =========================================================

ROOT = Path(__file__).resolve().parent.parent

SOURCE = (
    ROOT
    / "data"
    / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

REPORT_DIR = ROOT / "reports"


# =========================================================
# 2. HELPER FUNCTIONS
# =========================================================

def clean_text(value):
    if pd.isna(value):
        return None

    value = str(value).strip().upper()

    if value in ("", "NAN", "NONE", "NULL", "<NA>"):
        return None

    return value


def coordinate_key(latitude, longitude):
    if pd.isna(latitude) or pd.isna(longitude):
        return None

    return (
        round(float(latitude), 6),
        round(float(longitude), 6)
    )


def text_matches(current, historical_values):
    current = clean_text(current)

    values = {
        clean_text(value)
        for value in historical_values
    }

    values.discard(None)

    return current is not None and current in values


def depth_matches(current, historical_values):
    if pd.isna(current):
        return False

    values = pd.to_numeric(
        pd.Series(historical_values),
        errors="coerce"
    ).dropna()

    if values.empty:
        return False

    return bool(
        (values - float(current)).abs().lt(0.000001).any()
    )


def text_values(series):
    values = {
        clean_text(value)
        for value in series.dropna().unique()
    }

    values.discard(None)

    return ", ".join(sorted(values))


def numeric_values(series):
    values = sorted(
        set(
            pd.to_numeric(
                series,
                errors="coerce"
            ).dropna().astype(float)
        )
    )

    return ", ".join(f"{value:g}" for value in values)


# =========================================================
# 3. LOAD AND VALIDATE DATA
# =========================================================

if not SOURCE.exists():
    raise FileNotFoundError(
        f"Dataset not found: {SOURCE}"
    )

df = pd.read_csv(
    SOURCE,
    low_memory=False
)

df.columns = df.columns.str.strip()

required_columns = [
    "District",
    "Village",
    "Block",
    "Hyd_Formation",
    "Latitude",
    "Longitude",
    "Depth_bgl",
    "Type of Well",
    "Date"
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )


# =========================================================
# 4. FILTER AJMER
# =========================================================

df["District"] = (
    df["District"]
    .astype("string")
    .str.strip()
    .str.upper()
)

df = df[
    df["District"] == "AJMER"
].copy()

df.reset_index(drop=True, inplace=True)

df["Date"] = pd.to_datetime(
    df["Date"].astype("string").str.strip(),
    format="%d-%m-%Y",
    errors="coerce"
)

for column in [
    "Latitude",
    "Longitude",
    "Depth_bgl"
]:
    df[column] = pd.to_numeric(
        df[column],
        errors="coerce"
    )

for column in [
    "Village",
    "Block",
    "Hyd_Formation",
    "Type of Well"
]:
    df[column] = df[column].map(clean_text)


# =========================================================
# 5. SEPARATE KNOWN AND MISSING WELL TYPES
# =========================================================

missing = df[
    df["Type of Well"].isna()
].copy()

known = df[
    df["Type of Well"].notna()
].copy()


# =========================================================
# 6. BUILD HISTORICAL COORDINATE LOOKUP
# =========================================================

known["coordinate_key"] = known.apply(
    lambda row: coordinate_key(
        row["Latitude"],
        row["Longitude"]
    ),
    axis=1
)

historical_groups = {
    key: group
    for key, group in known.groupby(
        "coordinate_key",
        dropna=True
    )
}


# =========================================================
# 7. INSPECT MISSING WELL TYPE RECORDS
# =========================================================

diagnostics = []

for idx, row in missing.iterrows():

    key = coordinate_key(
        row["Latitude"],
        row["Longitude"]
    )

    historical = historical_groups.get(key)

    if historical is None:

        diagnostics.append({
            "source_index": idx,
            "Date": row["Date"],
            "Village": row["Village"],
            "Block": row["Block"],
            "Latitude": row["Latitude"],
            "Longitude": row["Longitude"],
            "Hyd_Formation": row["Hyd_Formation"],
            "Depth_bgl": row["Depth_bgl"],
            "Historical_Type": None,
            "Historical_Villages": None,
            "Historical_Blocks": None,
            "Historical_Formations": None,
            "Historical_Depths": None,
            "Historical_Record_Count": 0,
            "Historical_Type_Count": 0,
            "Village_Match": False,
            "Block_Match": False,
            "Formation_Match": False,
            "Depth_Match": False,
            "classification": "NO_EXACT_COORDINATE_MATCH"
        })

        continue

    historical_types = sorted(
        historical["Type of Well"]
        .dropna()
        .unique()
    )

    village_match = text_matches(
        row["Village"],
        historical["Village"].dropna()
    )

    block_match = text_matches(
        row["Block"],
        historical["Block"].dropna()
    )

    formation_match = text_matches(
        row["Hyd_Formation"],
        historical["Hyd_Formation"].dropna()
    )

    depth_match = depth_matches(
        row["Depth_bgl"],
        historical["Depth_bgl"].dropna()
    )

    if len(historical_types) > 1:
        classification = "AMBIGUOUS_MULTIPLE_HISTORICAL_TYPES"
        historical_type = ", ".join(historical_types)

    elif len(historical_types) == 0:
        classification = "NO_HISTORICAL_TYPE_AVAILABLE"
        historical_type = None

    elif not all([
        village_match,
        block_match,
        formation_match,
        depth_match
    ]):
        classification = "METADATA_MISMATCH"
        historical_type = historical_types[0]

    else:
        classification = "CONSISTENT_HISTORICAL_MATCH"
        historical_type = historical_types[0]

    diagnostics.append({
        "source_index": idx,
        "Date": row["Date"],
        "Village": row["Village"],
        "Block": row["Block"],
        "Latitude": row["Latitude"],
        "Longitude": row["Longitude"],
        "Hyd_Formation": row["Hyd_Formation"],
        "Depth_bgl": row["Depth_bgl"],
        "Historical_Type": historical_type,
        "Historical_Villages": text_values(
            historical["Village"]
        ),
        "Historical_Blocks": text_values(
            historical["Block"]
        ),
        "Historical_Formations": text_values(
            historical["Hyd_Formation"]
        ),
        "Historical_Depths": numeric_values(
            historical["Depth_bgl"]
        ),
        "Historical_Record_Count": len(historical),
        "Historical_Type_Count": len(historical_types),
        "Village_Match": village_match,
        "Block_Match": block_match,
        "Formation_Match": formation_match,
        "Depth_Match": depth_match,
        "classification": classification
    })


# =========================================================
# 8. CREATE DIAGNOSTIC DATAFRAME
# =========================================================

output = pd.DataFrame(diagnostics)

if output.empty:
    raise RuntimeError(
        "No missing well type records were inspected."
    )


# =========================================================
# 9. CREATE ISSUE REPORTS
# =========================================================

block_issues = output[
    (output["classification"] == "METADATA_MISMATCH")
    & (~output["Block_Match"])
].copy()

depth_issues = output[
    (output["classification"] == "METADATA_MISMATCH")
    & (~output["Depth_Match"])
].copy()

ambiguous = output[
    output["classification"]
    == "AMBIGUOUS_MULTIPLE_HISTORICAL_TYPES"
].copy()

unmatched = output[
    output["classification"]
    == "NO_EXACT_COORDINATE_MATCH"
].copy()


# =========================================================
# 10. SAVE DETAILED REPORTS
# =========================================================

REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

output.to_csv(
    REPORT_DIR / "well_type_recovery_diagnostics.csv",
    index=False
)

block_issues.to_csv(
    REPORT_DIR / "well_type_block_mismatches.csv",
    index=False
)

depth_issues.to_csv(
    REPORT_DIR / "well_type_depth_mismatches.csv",
    index=False
)

ambiguous.to_csv(
    REPORT_DIR / "well_type_ambiguous_coordinates.csv",
    index=False
)

unmatched.to_csv(
    REPORT_DIR / "well_type_unmatched_coordinates.csv",
    index=False
)


# =========================================================
# 11. MINIMAL TERMINAL SUMMARY
# =========================================================

print("\nWELL TYPE RECOVERY SUMMARY")
print("=" * 40)

print("Ajmer records:", len(df))
print("Missing well types:", len(missing))
print("Records inspected:", len(output))

print("\nCLASSIFICATION COUNTS")

for label, count in output["classification"].value_counts().items():
    print(f"{label}: {count}")

print("\nMISMATCH COUNTS")

print("Block mismatches:", len(block_issues))
print("Depth mismatches:", len(depth_issues))
print("Ambiguous coordinates:", len(ambiguous))
print("Unmatched coordinates:", len(unmatched))

print("\nDetailed reports saved in:", REPORT_DIR)
print("INSPECTION FINISHED")
