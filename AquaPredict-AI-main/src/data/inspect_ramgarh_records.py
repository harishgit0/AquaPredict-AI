
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

FILE = (
    ROOT / "data" / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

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

for col in ["Latitude", "Longitude", "Depth_bgl", "Water Level"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df["Type of Well"] = (
    df["Type of Well"].astype("string").str.strip().str.upper()
)

# Ramgarh coordinates from the unmatched 2024 records
target_lat = 25.961748
target_lon = 74.451847

# Find records at the exact historical coordinate
historical = df[
    (df["Village"].astype("string").str.upper() == "RAMGARH")
    & (df["Latitude"].sub(25.961725).abs() < 0.000001)
    & (df["Longitude"].sub(74.451836).abs() < 0.000001)
].copy()

# Find the 2024 records
recent = df[
    (df["Latitude"].sub(target_lat).abs() < 0.000001)
    & (df["Longitude"].sub(target_lon).abs() < 0.000001)
].copy()

columns = [
    "Village",
    "Date",
    "Latitude",
    "Longitude",
    "Type of Well",
    "Hyd_Formation",
    "Depth_bgl",
    "Water Level"
]

print("\nRAMGARH HISTORICAL RECORDS")
print("=" * 70)

print(historical[columns].sort_values("Date").to_string(index=False))

print("\n2024 RAMGARH RECORDS")
print("=" * 70)

print(recent[columns].sort_values("Date").to_string(index=False))

print("\nHISTORICAL DEPTH BY WELL TYPE")
print("=" * 70)

print(
    historical.groupby("Type of Well")["Depth_bgl"]
    .agg(["count", "min", "max", "nunique"])
    .to_string()
)

print("\nRAMGARH INSPECTION FINISHED")
