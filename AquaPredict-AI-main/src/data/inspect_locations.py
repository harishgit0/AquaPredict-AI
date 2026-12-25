
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

FILE = (
    ROOT / "data" / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

print("\nAQUAPREDICT AI - LOCATION IDENTITY AUDIT\n")

df = pd.read_csv(FILE, low_memory=False)
df.columns = df.columns.str.strip()

# Filter Ajmer
df["District"] = (
    df["District"].astype(str).str.strip().str.upper()
)
ajmer = df[df["District"] == "AJMER"].copy()

# Standardize fields
for col in ["Village", "Block", "Hyd_Formation", "Type of Well"]:
    ajmer[col] = ajmer[col].astype("string").str.strip()

# Parse dates correctly
ajmer["Date"] = pd.to_datetime(
    ajmer["Date"].astype("string").str.strip(),
    format="%d-%m-%Y",
    errors="coerce"
)

# Convert coordinates and measurements
for col in ["Latitude", "Longitude", "Water Level", "Depth_bgl"]:
    ajmer[col] = pd.to_numeric(ajmer[col], errors="coerce")

# --------------------------------------------------
# 1. COORDINATE QUALITY
# --------------------------------------------------

print("=" * 65)
print("1. COORDINATE QUALITY")
print("=" * 65)

print("Missing latitude:", ajmer["Latitude"].isna().sum())
print("Missing longitude:", ajmer["Longitude"].isna().sum())

print(
    "Unique coordinate pairs:",
    ajmer[["Latitude", "Longitude"]].drop_duplicates().shape[0]
)

# --------------------------------------------------
# 2. OBSERVATIONS PER COORDINATE
# --------------------------------------------------

print("\n" + "=" * 65)
print("2. OBSERVATIONS PER COORDINATE")
print("=" * 65)

location_counts = (
    ajmer.groupby(
        ["Latitude", "Longitude"],
        dropna=True
    )
    .agg(
        records=("Date", "size"),
        unique_dates=("Date", "nunique"),
        villages=("Village", "nunique"),
        well_types=("Type of Well", "nunique")
    )
    .reset_index()
)

print(location_counts["records"].describe().round(2))

print("\nLocations with most observations:")
print(
    location_counts.sort_values(
        "records", ascending=False
    ).head(10).to_string(index=False)
)

# --------------------------------------------------
# 3. SAME COORDINATE AND DATE CHECK
# --------------------------------------------------

print("\n" + "=" * 65)
print("3. SAME COORDINATE + DATE CHECK")
print("=" * 65)

valid = ajmer.dropna(
    subset=["Latitude", "Longitude", "Date"]
).copy()

coordinate_date = ["Latitude", "Longitude", "Date"]

repeated = valid[
    valid.duplicated(
        subset=coordinate_date,
        keep=False
    )
].sort_values(coordinate_date)

print(
    "Rows sharing coordinate and date:",
    len(repeated)
)

print("\nSample repeated coordinate/date records:")

print(
    repeated[
        [
            "Latitude", "Longitude", "Date",
            "Village", "Type of Well",
            "Hyd_Formation", "Water Level", "Depth_bgl"
        ]
    ].head(20).to_string(index=False)
)

# --------------------------------------------------
# 4. WATER LEVEL AND DEPTH_BGL BY WELL TYPE
# --------------------------------------------------

print("\n" + "=" * 65)
print("4. MEASUREMENTS BY WELL TYPE")
print("=" * 65)

print(
    ajmer.groupby("Type of Well")[
        ["Water Level", "Depth_bgl"]
    ].agg(["count", "mean", "min", "max"]).round(2)
)

# --------------------------------------------------
# 5. FINAL SUMMARY
# --------------------------------------------------

print("\n" + "=" * 65)
print("5. LOCATION AUDIT SUMMARY")
print("=" * 65)

print("Total Ajmer records:", len(ajmer))
print("Unique villages:", ajmer["Village"].nunique())
print("Unique blocks:", ajmer["Block"].nunique())
print("Unique coordinate pairs:",
      ajmer[["Latitude", "Longitude"]].drop_duplicates().shape[0])

print("\nLOCATION AUDIT FINISHED")
