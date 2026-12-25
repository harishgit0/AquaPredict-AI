from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent

FILE = (
    ROOT / "data" / "raw"
    / "rajasthan_gw_manual_monthly_2011_2024.csv"
)

print("\nAQUAPREDICT AI - TEMPORAL COVERAGE AUDIT\n")

df = pd.read_csv(FILE, low_memory=False)
df.columns = df.columns.str.strip()

df["District"] = (
    df["District"].astype(str).str.strip().str.upper()
)
df = df[df["District"] == "AJMER"].copy()

df["Date"] = pd.to_datetime(
    df["Date"].astype("string").str.strip(),
    format="%d-%m-%Y",
    errors="coerce"
)

for col in ["Latitude", "Longitude", "Water Level"]:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df["Type of Well"] = (
    df["Type of Well"].astype("string").str.strip().str.upper()
)

# --------------------------------------------------
# 1. INVESTIGATE EXCLUDED RECORDS
# --------------------------------------------------

print("=" * 65)
print("1. RECORD VALIDITY")
print("=" * 65)

print("Total Ajmer records:", len(df))
print("Missing dates:", df["Date"].isna().sum())
print("Missing latitude:", df["Latitude"].isna().sum())
print("Missing longitude:", df["Longitude"].isna().sum())
print("Missing well type:", df["Type of Well"].isna().sum())
print("Missing Water Level:", df["Water Level"].isna().sum())

# --------------------------------------------------
# 2. OBSERVATION DATE DISTRIBUTION
# --------------------------------------------------

print("\n" + "=" * 65)
print("2. OBSERVATION DATE DISTRIBUTION")
print("=" * 65)

date_counts = (
    df.dropna(subset=["Date"])
    .groupby("Date")
    .size()
    .sort_index()
)

print("Unique observation dates:", len(date_counts))
print("\nRecords per observation date:")
print(date_counts.to_string())

# --------------------------------------------------
# 3. INTERVAL BETWEEN OBSERVATION DATES
# --------------------------------------------------

print("\n" + "=" * 65)
print("3. INTERVAL BETWEEN OBSERVATION DATES")
print("=" * 65)

intervals = date_counts.index.to_series().diff().dt.days.dropna()

print(intervals.describe())

print("\nInterval frequency (days):")
print(intervals.value_counts().sort_index().to_string())

# --------------------------------------------------
# 4. OBSERVATION INTERVAL PER PROVISIONAL WELL
# --------------------------------------------------

print("\n" + "=" * 65)
print("4. PER-WELL OBSERVATION INTERVAL")
print("=" * 65)

valid = df.dropna(
    subset=[
        "Latitude",
        "Longitude",
        "Date",
        "Type of Well"
    ]
).copy()

key = ["Latitude", "Longitude", "Type of Well"]

valid = valid.sort_values(key + ["Date"])

valid["Interval_Days"] = (
    valid.groupby(key)["Date"].diff().dt.days
)

per_well = (
    valid.groupby(key)
    .agg(
        records=("Date", "size"),
        first_date=("Date", "min"),
        last_date=("Date", "max"),
        median_interval_days=("Interval_Days", "median"),
        mean_interval_days=("Interval_Days", "mean")
    )
    .reset_index()
)

print("Number of provisional wells:", len(per_well))
print("\nMedian interval between observations per well:")
print(per_well["median_interval_days"].describe())

print("\nMost common median observation intervals:")
print(
    per_well["median_interval_days"]
    .value_counts(dropna=False)
    .head(15)
    .to_string()
)

# --------------------------------------------------
# 5. SAVE REPORT
# --------------------------------------------------

report_dir = ROOT / "reports"
report_dir.mkdir(exist_ok=True)

output = report_dir / "temporal_coverage_audit.txt"

with open(output, "w", encoding="utf-8") as f:
    f.write("AQUAPREDICT AI - TEMPORAL COVERAGE AUDIT\n\n")
    f.write(f"Total Ajmer records: {len(df)}\n")
    f.write(f"Valid provisional-well records: {len(valid)}\n")
    f.write(f"Unique observation dates: {len(date_counts)}\n\n")
    f.write("Records per date:\n")
    f.write(date_counts.to_string())
    f.write("\n\nIntervals between dates:\n")
    f.write(intervals.describe().to_string())
    f.write("\n\nPer-well median intervals:\n")
    f.write(
        per_well["median_interval_days"]
        .describe()
        .to_string()
    )

print("\nReport saved to:", output)
print("\nTEMPORAL COVERAGE AUDIT FINISHED")