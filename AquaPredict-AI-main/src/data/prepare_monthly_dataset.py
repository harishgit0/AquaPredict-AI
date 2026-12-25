
from pathlib import Path
import math
import pandas as pd


# =========================================================
# 1. PATHS AND CONFIGURATION
# =========================================================

ROOT = Path(__file__).resolve().parent.parent

SOURCE = (
    ROOT
    / "data"
    / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

OUTPUT = (
    ROOT
    / "data"
    / "processed"
    / "ajmer_monthly_curated_v2.csv"
)

REPORT_DIR = ROOT / "reports"

AUDIT_FILE = REPORT_DIR / "monthly_preparation_audit_v2.txt"

COORDINATE_PRECISION = 6

# Only explicitly reviewed spelling variations.
BLOCK_ALIASES = {
    "BHINAY": "BHINAI",
    "PISANGAN": "PEESANGAN",
}

# Ramgarh historical and 2024 coordinates.
RAMGARH_CURRENT_COORDS = (25.961748, 74.451847)
RAMGARH_HISTORICAL_COORDS = (25.961725, 74.451836)
RAMGARH_MAX_DISTANCE_METERS = 5.0

# Reviewed depth-change cases.
DEPTH_OVERRIDES = {
    (
        "NEEMERA (BARLI)",
        25.961865,
        74.775553,
        18.0,
    ): "DW",

    (
        "KIRAP",
        26.171307,
        74.552874,
        23.0,
    ): "DW",
}


# =========================================================
# 2. HELPER FUNCTIONS
# =========================================================

def clean_text(value):
    """Normalize text without modifying the original source columns."""

    if pd.isna(value):
        return None

    value = str(value).strip().upper()

    if value in ("", "NAN", "NONE", "NULL", "<NA>"):
        return None

    return value


def coordinate_key(latitude, longitude):
    """Create a rounded coordinate key."""

    if pd.isna(latitude) or pd.isna(longitude):
        return None

    return (
        round(float(latitude), COORDINATE_PRECISION),
        round(float(longitude), COORDINATE_PRECISION),
    )


def normalized_block(value):
    """Normalize only explicitly reviewed block aliases."""

    value = clean_text(value)

    if value is None:
        return None

    return BLOCK_ALIASES.get(value, value)


def haversine_distance_meters(lat1, lon1, lat2, lon2):
    """Calculate the distance between two coordinates in meters."""

    earth_radius = 6371000

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    return 2 * earth_radius * math.asin(
        math.sqrt(a)
    )


def single_historical_value(series):
    """Return a value only when history contains exactly one unique value."""

    values = {
        clean_text(value)
        for value in series.dropna()
    }

    values.discard(None)

    if len(values) != 1:
        return None

    return next(iter(values))


def single_historical_depth(series):
    """Return a depth only when history contains exactly one unique value."""

    values = sorted(
        set(
            pd.to_numeric(
                series,
                errors="coerce"
            ).dropna().astype(float)
        )
    )

    if len(values) != 1:
        return None

    return values[0]


def metadata_is_consistent(row, historical):
    """
    Strict matching.

    Block names must match exactly after basic text cleanup.
    Spelling aliases are handled separately.
    """

    historical_village = single_historical_value(
        historical["Village"]
    )

    historical_block = single_historical_value(
        historical["Block"]
    )

    historical_formation = single_historical_value(
        historical["Hyd_Formation"]
    )

    historical_depth = single_historical_depth(
        historical["Depth_bgl"]
    )

    historical_type = single_historical_value(
        historical["Type of Well"]
    )

    if any(value is None for value in [
        historical_village,
        historical_block,
        historical_formation,
        historical_depth,
        historical_type,
    ]):
        return None

    if pd.isna(row["Depth_bgl"]):
        return None

    village_match = (
        clean_text(row["Village"]) == historical_village
    )

    # IMPORTANT: exact match only.
    # Do not normalize spelling aliases here.
    block_match = (
        clean_text(row["Block"]) == historical_block
    )

    formation_match = (
        clean_text(row["Hyd_Formation"])
        == historical_formation
    )

    depth_match = math.isclose(
        float(row["Depth_bgl"]),
        float(historical_depth),
        abs_tol=0.000001
    )

    if all([
        village_match,
        block_match,
        formation_match,
        depth_match,
    ]):
        return historical_type

    return None


def build_well_id(latitude, longitude, well_type):
    """Build a deterministic provisional well ID."""

    if (
        pd.isna(latitude)
        or pd.isna(longitude)
        or pd.isna(well_type)
    ):
        return pd.NA

    lat = round(float(latitude), COORDINATE_PRECISION)
    lon = round(float(longitude), COORDINATE_PRECISION)

    normalized_type = (
        str(well_type)
        .strip()
        .upper()
        .replace(" ", "_")
    )

    return (
        f"AJM_{lat:.6f}_{lon:.6f}_{normalized_type}"
    )


# =========================================================
# 3. VALIDATE SOURCE DATASET
# =========================================================

if not SOURCE.exists():
    raise FileNotFoundError(
        f"Source dataset not found: {SOURCE}"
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
    "Date",
    "Water Level",
]

missing_columns = [
    column
    for column in required_columns
    if column not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing required columns: {missing_columns}"
    )


# =========================================================
# 4. PRESERVE ORIGINAL SOURCE VALUES
# =========================================================

df["Type_of_Well_Original"] = df["Type of Well"].copy()

df["Well_Type_Provenance"] = "observed_in_source"


# =========================================================
# 5. FILTER AJMER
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

df = df.reset_index(drop=True)


# =========================================================
# 6. NORMALIZE DATA TYPES
# =========================================================

df["Date"] = pd.to_datetime(
    df["Date"].astype("string").str.strip(),
    format="%d-%m-%Y",
    errors="coerce"
)

for column in [
    "Latitude",
    "Longitude",
    "Depth_bgl",
    "Water Level",
    "RL (m)",
]:
    if column in df.columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

for column in [
    "Village",
    "Block",
    "Hyd_Formation",
    "Type of Well",
]:
    df[column] = df[column].map(clean_text)


# =========================================================
# 7. BUILD HISTORICAL LOOKUP
# =========================================================

known = df[
    df["Type of Well"].notna()
].copy()

known["coordinate_key"] = known.apply(
    lambda row: coordinate_key(
        row["Latitude"],
        row["Longitude"]
    ),
    axis=1
)

historical_groups = {
    key: group.copy()
    for key, group in known.groupby(
        "coordinate_key",
        dropna=True
    )
}


# =========================================================
# 8. INITIALIZE RECOVERY COUNTERS
# =========================================================

original_missing_count = int(
    df["Type_of_Well_Original"].isna().sum()
)

exact_recovered = 0
block_alias_recovered = 0
depth_override_recovered = 0
ramgarh_recovered = 0

unresolved_ambiguous = 0
unresolved_unmatched = 0
unresolved_metadata = 0


# =========================================================
# 9. RECOVER MISSING WELL TYPES
# =========================================================

for idx in df.index:

    if pd.notna(df.at[idx, "Type of Well"]):
        continue

    row = df.loc[idx]

    key = coordinate_key(
        row["Latitude"],
        row["Longitude"]
    )

    historical = historical_groups.get(key)

    # -----------------------------------------------------
    # CASE A: EXACT HISTORICAL COORDINATE MATCH
    # -----------------------------------------------------

    if historical is not None:

        historical_types = sorted(
            historical["Type of Well"]
            .dropna()
            .unique()
        )

        # Multiple historical well types.
        if len(historical_types) > 1:

            unresolved_ambiguous += 1

            df.at[idx, "Well_Type_Provenance"] = (
                "unresolved_multiple_historical_well_types"
            )

            continue

        # No historical well type.
        if len(historical_types) == 0:

            unresolved_metadata += 1

            df.at[idx, "Well_Type_Provenance"] = (
                "unresolved_no_historical_type"
            )

            continue

        historical_type = historical_types[0]

        # -------------------------------------------------
        # CASE A1: STRICT HISTORICAL MATCH
        # -------------------------------------------------

        recovered_type = metadata_is_consistent(
            row,
            historical
        )

        if recovered_type is not None:

            df.at[idx, "Type of Well"] = recovered_type

            df.at[idx, "Well_Type_Provenance"] = (
                "historical_coordinate_metadata_match"
            )

            exact_recovered += 1

            continue

        # -------------------------------------------------
        # CASE A2: REVIEWED BLOCK SPELLING VARIATIONS
        # -------------------------------------------------

        historical_block = single_historical_value(
            historical["Block"]
        )

        current_block = clean_text(row["Block"])

        historical_village = single_historical_value(
            historical["Village"]
        )

        historical_formation = single_historical_value(
            historical["Hyd_Formation"]
        )

        historical_depth = single_historical_depth(
            historical["Depth_bgl"]
        )

        current_village = clean_text(row["Village"])

        current_formation = clean_text(
            row["Hyd_Formation"]
        )

        block_alias_matches = (
            current_block in BLOCK_ALIASES
            and normalized_block(current_block)
            == normalized_block(historical_block)
        )

        other_metadata_matches = (
            current_village == historical_village
            and current_formation == historical_formation
        )

        depth_matches = (
            historical_depth is not None
            and pd.notna(row["Depth_bgl"])
            and math.isclose(
                float(row["Depth_bgl"]),
                float(historical_depth),
                abs_tol=0.000001
            )
        )

        if (
            block_alias_matches
            and other_metadata_matches
            and depth_matches
        ):

            df.at[idx, "Type of Well"] = historical_type

            df.at[idx, "Well_Type_Provenance"] = (
                "historical_match_block_alias_normalized"
            )

            block_alias_recovered += 1

            continue

        # -------------------------------------------------
        # CASE A3: REVIEWED DEPTH-CHANGE OVERRIDES
        # -------------------------------------------------

        override_key = (
            current_village,
            round(float(row["Latitude"]), 6),
            round(float(row["Longitude"]), 6),
            round(float(row["Depth_bgl"]), 2)
            if pd.notna(row["Depth_bgl"])
            else None,
        )

        expected_type = DEPTH_OVERRIDES.get(
            override_key
        )

        if (
            expected_type is not None
            and historical_type == expected_type
            and current_formation == historical_formation
            and current_village == historical_village
        ):

            df.at[idx, "Type of Well"] = expected_type

            df.at[idx, "Well_Type_Provenance"] = (
                "provisional_historical_type_depth_change"
            )

            depth_override_recovered += 1

            continue

        # -------------------------------------------------
        # CASE A4: UNRESOLVED METADATA MISMATCH
        # -------------------------------------------------

        unresolved_metadata += 1

        df.at[idx, "Well_Type_Provenance"] = (
            "unresolved_metadata_mismatch"
        )

        continue

    # =====================================================
    # CASE B: RAMGARH NEARBY COORDINATE MATCH
    # =====================================================

    village = clean_text(row["Village"])
    formation = clean_text(row["Hyd_Formation"])

    current_depth = row["Depth_bgl"]

    is_ramgarh_candidate = (
        village == "RAMGARH"
        and formation == "GNEISS"
        and pd.notna(current_depth)
        and math.isclose(
            float(current_depth),
            35.0,
            abs_tol=0.000001
        )
    )

    if is_ramgarh_candidate:

        distance = haversine_distance_meters(
            row["Latitude"],
            row["Longitude"],
            RAMGARH_HISTORICAL_COORDS[0],
            RAMGARH_HISTORICAL_COORDS[1]
        )

        if distance <= RAMGARH_MAX_DISTANCE_METERS:

            historical_ramgarh = historical_groups.get(
                coordinate_key(
                    *RAMGARH_HISTORICAL_COORDS
                )
            )

            if historical_ramgarh is not None:

                historical_types = sorted(
                    historical_ramgarh["Type of Well"]
                    .dropna()
                    .unique()
                )

                historical_dw = historical_ramgarh[
                    historical_ramgarh["Type of Well"] == "DW"
                ]

                historical_dw_depths = pd.to_numeric(
                    historical_dw["Depth_bgl"],
                    errors="coerce"
                ).dropna()

                has_dw_depth_35 = (
                    not historical_dw_depths.empty
                    and historical_dw_depths
                    .sub(35.0)
                    .abs()
                    .lt(0.000001)
                    .any()
                )

                same_village = (
                    historical_ramgarh["Village"]
                    .map(clean_text)
                    .eq("RAMGARH")
                    .all()
                )

                same_formation = (
                    historical_ramgarh["Hyd_Formation"]
                    .map(clean_text)
                    .eq("GNEISS")
                    .all()
                )

                if (
                    "DW" in historical_types
                    and has_dw_depth_35
                    and same_village
                    and same_formation
                ):

                    df.at[idx, "Type of Well"] = "DW"

                    df.at[idx, "Well_Type_Provenance"] = (
                        "provisional_ramgarh_nearby_coordinate_match"
                    )

                    # Use historical coordinates for the
                    # provisional well ID.
                    df.at[idx, "Latitude"] = (
                        RAMGARH_HISTORICAL_COORDS[0]
                    )

                    df.at[idx, "Longitude"] = (
                        RAMGARH_HISTORICAL_COORDS[1]
                    )

                    ramgarh_recovered += 1

                    continue

    # =====================================================
    # CASE C: NO SAFE RECOVERY
    # =====================================================

    unresolved_unmatched += 1

    df.at[idx, "Well_Type_Provenance"] = (
        "unresolved_missing_or_unmatched_historical_record"
    )


# =========================================================
# 10. BUILD PROVISIONAL WELL IDS
# =========================================================

df["Provisional_Well_ID"] = df.apply(
    lambda row: build_well_id(
        row["Latitude"],
        row["Longitude"],
        row["Type of Well"]
    ),
    axis=1
)


# =========================================================
# 11. QUALITY CHECKS
# =========================================================

valid_key_rows = df[
    df["Provisional_Well_ID"].notna()
    & df["Date"].notna()
]

duplicate_well_dates = int(
    valid_key_rows.duplicated(
        subset=[
            "Provisional_Well_ID",
            "Date"
        ],
        keep=False
    ).sum()
)

remaining_missing_types = int(
    df["Type of Well"].isna().sum()
)

unique_wells = int(
    df["Provisional_Well_ID"].nunique()
)

missing_dates = int(
    df["Date"].isna().sum()
)

missing_latitude = int(
    df["Latitude"].isna().sum()
)

missing_longitude = int(
    df["Longitude"].isna().sum()
)

missing_water_level = int(
    df["Water Level"].isna().sum()
)


# =========================================================
# 12. RECOVERY TOTALS
# =========================================================

total_recovered = (
    exact_recovered
    + block_alias_recovered
    + depth_override_recovered
    + ramgarh_recovered
)

if total_recovered + remaining_missing_types != original_missing_count:
    raise RuntimeError(
        "Recovery accounting mismatch. "
        f"Recovered={total_recovered}, "
        f"Remaining={remaining_missing_types}, "
        f"Original missing={original_missing_count}"
    )

if duplicate_well_dates > 0:
    raise RuntimeError(
        f"Duplicate provisional well-date rows found: "
        f"{duplicate_well_dates}"
    )


# =========================================================
# 13. PROVENANCE SUMMARY
# =========================================================

provenance_counts = (
    df["Well_Type_Provenance"]
    .value_counts(dropna=False)
)


# =========================================================
# 14. SAVE CURATED DATASET
# =========================================================

OUTPUT.parent.mkdir(
    parents=True,
    exist_ok=True
)

REPORT_DIR.mkdir(
    parents=True,
    exist_ok=True
)

df.to_csv(
    OUTPUT,
    index=False
)


# =========================================================
# 15. WRITE AUDIT REPORT
# =========================================================

audit_lines = [
    "AQUAPREDICT AI - MONTHLY DATA PREPARATION AUDIT",
    "=" * 60,
    f"Ajmer records: {len(df)}",
    f"Original missing well types: {original_missing_count}",
    "",
    "RECOVERY SUMMARY",
    "-" * 40,
    f"Strict historical matches: {exact_recovered}",
    f"Block alias recoveries: {block_alias_recovered}",
    f"Provisional depth-change recoveries: {depth_override_recovered}",
    f"Provisional Ramgarh recoveries: {ramgarh_recovered}",
    f"Total recovered: {total_recovered}",
    f"Remaining missing well types: {remaining_missing_types}",
    "",
    "DATA QUALITY CHECKS",
    "-" * 40,
    f"Unique provisional well IDs: {unique_wells}",
    f"Duplicate well-date rows: {duplicate_well_dates}",
    f"Missing dates: {missing_dates}",
    f"Missing latitude: {missing_latitude}",
    f"Missing longitude: {missing_longitude}",
    f"Missing Water Level: {missing_water_level}",
    "",
    "WELL TYPE PROVENANCE",
    "-" * 40,
]

for label, count in provenance_counts.items():
    audit_lines.append(f"{label}: {count}")

audit_lines.extend([
    "",
    "RECONCILED WELL TYPE COUNTS",
    "-" * 40,
])

type_counts = (
    df["Type of Well"]
    .fillna("UNRESOLVED")
    .value_counts()
)

for label, count in type_counts.items():
    audit_lines.append(f"{label}: {count}")

audit_lines.extend([
    "",
    "OUTPUT FILE",
    str(OUTPUT),
    "",
    "NOTE",
    (
        "Recovered well types are inferred from historical metadata. "
        "Provisional recoveries are explicitly identified in provenance."
    ),
])

AUDIT_FILE.write_text(
    "\n".join(audit_lines),
    encoding="utf-8"
)


# =========================================================
# 16. CONCISE TERMINAL OUTPUT
# =========================================================

print("\nAQUAPREDICT AI - DATA PREPARATION")
print("=" * 42)

print("Ajmer records:", len(df))
print("Originally missing well types:", original_missing_count)

print("\nRECOVERY")
print("Strict historical matches:", exact_recovered)
print("Block alias recoveries:", block_alias_recovered)
print("Depth-change recoveries:", depth_override_recovered)
print("Ramgarh recoveries:", ramgarh_recovered)

print("Total recovered:", total_recovered)
print("Remaining unresolved:", remaining_missing_types)

print("\nQUALITY CHECKS")
print("Unique provisional wells:", unique_wells)
print("Duplicate well-date rows:", duplicate_well_dates)
print("Missing dates:", missing_dates)
print("Missing latitude:", missing_latitude)
print("Missing longitude:", missing_longitude)
print("Missing Water Level:", missing_water_level)

print("\nFILES SAVED")
print(OUTPUT)
print(AUDIT_FILE)

print("\nDATA PREPARATION FINISHED")
