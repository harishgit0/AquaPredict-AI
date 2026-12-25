
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

FILE = (
    ROOT / "data" / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

print("\nAQUAPREDICT AI - MISSING WELL TYPE AUDIT\n")

df = pd.read_csv(FILE, low_memory=False)
df.columns = df.columns.str.strip()

df["District"] = (
    df["District"].astype("string").str.strip().str.upper()
)

df = df[df["District"] == "AJMER"].copy()

df["Date"] = pd.to_datetime(
    df["Date"].astype("string").str.strip(),
    format="%d-%m-%Y",
    errors="coerce"
)

for col in ["Latitude", "Longitude", "Water Level", "Depth_bgl"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df["Type of Well"] = (
    df["Type of Well"].astype("string").str.strip().str.upper()
)

missing = df[df["Type of Well"].isna()].copy()
known = df[df["Type of Well"].notna()].copy()

print("=" * 60)
print("1. MISSING WELL TYPE SUMMARY")
print("=" * 60)

print("Total Ajmer records:", len(df))
print("Missing well type:", len(missing))
print("Known well type:", len(known))

print("\nMissing well type records by date:")
print(missing.groupby("Date").size().to_string())

print("\n" + "=" * 60)
print("2. LOCATION OVERLAP WITH KNOWN WELLS")
print("=" * 60)

known_locations = known[
    ["Latitude", "Longitude"]
].drop_duplicates()

missing["Location_Matches_Known"] = missing.set_index(
    ["Latitude", "Longitude"]
).index.isin(
    known_locations.set_index(
        ["Latitude", "Longitude"]
    ).index
)

print(
    missing["Location_Matches_Known"]
    .value_counts(dropna=False)
    .to_string()
)

print("\n" + "=" * 60)
print("3. SAMPLE MISSING WELL TYPE RECORDS")
print("=" * 60)

columns = [
    "Village",
    "Block",
    "Hyd_Formation",
    "Latitude",
    "Longitude",
    "Date",
    "Water Level",
    "Depth_bgl"
]

print(
    missing[columns]
    .head(20)
    .to_string(index=False)
)

print("\n" + "=" * 60)
print("4. POSSIBLE MATCHES WITH KNOWN WELL RECORDS")
print("=" * 60)

known_keys = known[
    ["Latitude", "Longitude", "Type of Well"]
].drop_duplicates()

for _, row in missing.head(15).iterrows():

    matches = known_keys[
        (known_keys["Latitude"] == row["Latitude"])
        & (known_keys["Longitude"] == row["Longitude"])
    ]

    print(
        "\nLocation:",
        row["Latitude"],
        row["Longitude"]
    )

    if len(matches) > 0:
        print(
            "Known well types at this location:",
            matches["Type of Well"].tolist()
        )
    else:
        print("No known well-type match at this location.")

print("\nMISSING WELL TYPE AUDIT FINISHED")
