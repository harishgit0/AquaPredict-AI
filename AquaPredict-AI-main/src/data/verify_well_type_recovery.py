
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

for col in ["Latitude", "Longitude", "Depth_bgl"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

for col in ["Type of Well", "Village", "Block", "Hyd_Formation"]:
    df[col] = df[col].astype("string").str.strip().str.upper()

missing = df[df["Type of Well"].isna()].copy()
known = df[df["Type of Well"].notna()].copy()

key = ["Latitude", "Longitude"]

# Historical metadata for each coordinate
summary = (
    known.groupby(key)
    .agg(
        known_types=("Type of Well", "nunique"),
        known_type_values=(
            "Type of Well",
            lambda x: ", ".join(sorted(x.dropna().unique()))
        ),
        known_villages=("Village", "nunique"),
        known_blocks=("Block", "nunique"),
        known_formations=("Hyd_Formation", "nunique"),
        known_depths=("Depth_bgl", "nunique")
    )
    .reset_index()
)

result = missing.merge(
    summary,
    on=key,
    how="left"
)

result["known_types"] = result["known_types"].fillna(0).astype(int)

def classify(row):
    if row["known_types"] == 0:
        return "NO_HISTORICAL_MATCH"
    if row["known_types"] > 1:
        return "MULTIPLE_WELL_TYPES"
    if (
        row["known_villages"] > 1
        or row["known_blocks"] > 1
        or row["known_formations"] > 1
        or row["known_depths"] > 1
    ):
        return "METADATA_CONFLICT"
    return "ONE_TYPE_METADATA_CONSISTENT"

result["Recovery_Status"] = result.apply(classify, axis=1)

print("\nAQUAPREDICT AI - WELL TYPE RECOVERY VERIFICATION\n")

print("=" * 65)
print("1. RECOVERY CLASSIFICATION")
print("=" * 65)

print(result["Recovery_Status"].value_counts().to_string())

print("\nTotal missing well types:", len(result))
print(
    "Records with one type and consistent metadata:",
    (result["Recovery_Status"] == "ONE_TYPE_METADATA_CONSISTENT").sum()
)

print("\n" + "=" * 65)
print("2. POSSIBLE AMBIGUOUS OR CONFLICTING RECORDS")
print("=" * 65)

problem = result[
    result["Recovery_Status"] != "ONE_TYPE_METADATA_CONSISTENT"
]

columns = [
    "Village",
    "Latitude",
    "Longitude",
    "Date",
    "Water Level",
    "Depth_bgl",
    "known_type_values",
    "known_villages",
    "known_formations",
    "known_depths",
    "Recovery_Status"
]

print("Records requiring investigation:", len(problem))

if len(problem) > 0:
    print(problem[columns].to_string(index=False))

print("\n" + "=" * 65)
print("3. UNIQUE TYPE CANDIDATES")
print("=" * 65)

safe = result[
    result["Recovery_Status"] == "ONE_TYPE_METADATA_CONSISTENT"
]

print("Potentially recoverable records:", len(safe))

print("\nProposed type distribution:")
print(safe["known_type_values"].value_counts().to_string())

# Save audit output, not a modified training dataset
report_dir = ROOT / "reports"
report_dir.mkdir(exist_ok=True)

output = report_dir / "well_type_recovery_audit.csv"
result.to_csv(output, index=False)

print("\nFull audit saved to:", output)
print("\nWELL TYPE RECOVERY VERIFICATION FINISHED")
