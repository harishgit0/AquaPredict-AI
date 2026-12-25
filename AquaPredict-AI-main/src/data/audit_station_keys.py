
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

FILE = (
    ROOT / "data" / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

print("\nAQUAPREDICT AI - STATION KEY AUDIT\n")

df = pd.read_csv(FILE, low_memory=False)
df.columns = df.columns.str.strip()

# Filter Ajmer
df["District"] = (
    df["District"].astype(str).str.strip().str.upper()
)
df = df[df["District"] == "AJMER"].copy()

# Parse dates
df["Date"] = pd.to_datetime(
    df["Date"].astype("string").str.strip(),
    format="%d-%m-%Y",
    errors="coerce"
)

# Convert coordinates
for col in ["Latitude", "Longitude", "Water Level", "Depth_bgl"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

# Standardize well type
df["Type of Well"] = (
    df["Type of Well"].astype("string").str.strip().str.upper()
)

# Retain rows with valid location and date
valid = df.dropna(
    subset=["Latitude", "Longitude", "Date", "Type of Well"]
).copy()

# --------------------------------------------------
# 1. PROVISIONAL WELL IDENTIFIER
# --------------------------------------------------

print("=" * 65)
print("1. PROVISIONAL WELL IDENTIFIER")
print("=" * 65)

key = ["Latitude", "Longitude", "Type of Well"]

valid["Provisional_Well_ID"] = (
    valid.groupby(key, dropna=False).ngroup() + 1
)

print(
    "Unique coordinate + well type combinations:",
    valid["Provisional_Well_ID"].nunique()
)

print(
    "Total valid observations:",
    len(valid)
)

# --------------------------------------------------
# 2. SAME WELL + SAME DATE CHECK
# --------------------------------------------------

print("\n" + "=" * 65)
print("2. SAME WELL + SAME DATE CHECK")
print("=" * 65)

duplicate_key = key + ["Date"]

repeated = valid[
    valid.duplicated(
        subset=duplicate_key,
        keep=False
    )
].sort_values(duplicate_key)

print(
    "Rows with repeated provisional well/date:",
    len(repeated)
)

print(
    "Number of repeated well/date groups:",
    repeated.groupby(duplicate_key).ngroups
)

if not repeated.empty:
    print("\nSample repeated records:")

    print(
        repeated[
            [
                "Provisional_Well_ID",
                "Latitude",
                "Longitude",
                "Village",
                "Type of Well",
                "Date",
                "Water Level",
                "Depth_bgl"
            ]
        ].head(20).to_string(index=False)
    )

# --------------------------------------------------
# 3. WELL METADATA CONSISTENCY
# --------------------------------------------------

print("\n" + "=" * 65)
print("3. WELL METADATA CONSISTENCY")
print("=" * 65)

for col in ["Village", "Block", "Hyd_Formation", "Depth_bgl"]:
    if col in valid.columns:
        metadata = (
            valid.groupby("Provisional_Well_ID")[col]
            .nunique(dropna=True)
        )

        print(
            f"Wells with multiple {col} values:",
            (metadata > 1).sum()
        )

# --------------------------------------------------
# 4. OBSERVATIONS PER WELL
# --------------------------------------------------

print("\n" + "=" * 65)
print("4. OBSERVATIONS PER PROVISIONAL WELL")
print("=" * 65)

well_summary = (
    valid.groupby("Provisional_Well_ID")
    .agg(
        records=("Date", "size"),
        unique_dates=("Date", "nunique"),
        village=("Village", "first"),
        well_type=("Type of Well", "first"),
        mean_water_level=("Water Level", "mean"),
        mean_depth_bgl=("Depth_bgl", "mean")
    )
    .reset_index()
)

print(well_summary["records"].describe().round(2))

print("\nTop 10 wells by observation count:")

print(
    well_summary.sort_values(
        "records", ascending=False
    ).head(10).round(2).to_string(index=False)
)

# --------------------------------------------------
# 5. FINAL SUMMARY
# --------------------------------------------------

print("\n" + "=" * 65)
print("5. FINAL SUMMARY")
print("=" * 65)

print("Ajmer valid records:", len(valid))
print("Provisional wells:", len(well_summary))
print("Repeated well/date rows:", len(repeated))

print("\nSTATION KEY AUDIT FINISHED")
